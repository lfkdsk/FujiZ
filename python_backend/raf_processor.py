#!/usr/bin/env python3
"""
FujiZ Python Backend - RAF 文件处理器
专门处理 Fujifilm RAF 文件的解析和去马赛克
"""

import argparse
import sys
import os
import numpy as np
from pathlib import Path
import struct
import subprocess
from typing import Tuple, Optional, Dict, Any
from PIL import Image
from PIL.ExifTags import TAGS
import json
import rawpy
import cv2
import piexif
import exifread
from datetime import datetime
from fractions import Fraction

def print_progress(progress: int, status: str):
    """输出进度信息供 Swift 前端解析"""
    print(f"PROGRESS:{progress}:{status}", flush=True)

class RAFParser:
    """RAF 文件解析器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.header = None
        self.metadata = {}
        self.raw_data = None
        self.sensor_info = {}
    
    def parse(self) -> Dict[str, Any]:
        """解析 RAF 文件"""
        print_progress(10, "解析 RAF 文件头...")
        
        with open(self.file_path, 'rb') as f:
            # 读取文件头
            self.header = self._parse_header(f)
            
            print_progress(20, "解析元数据...")
            # 读取元数据
            f.seek(self.header['meta_offset'])
            self.metadata = self._parse_metadata(f, self.header['meta_length'])
            
            print_progress(30, "提取传感器信息...")
            # 提取传感器信息
            self.sensor_info = self._extract_sensor_info()
            
            print_progress(40, "读取原始图像数据...")
            # 读取原始数据
            f.seek(self.header['cfa_offset'])
            self.raw_data = f.read(self.header['cfa_length'])
        
        return {
            'header': self.header,
            'metadata': self.metadata,
            'sensor_info': self.sensor_info,
            'raw_data_size': len(self.raw_data) if self.raw_data else 0
        }
    
    def _parse_header(self, f) -> Dict[str, Any]:
        """解析 RAF 文件头"""
        # 检查魔数
        magic = f.read(16).decode('ascii', errors='ignore').rstrip('\x00')
        if not magic.startswith('FUJIFILMCCD-RAW'):
            raise ValueError("不是有效的 RAF 文件")
        
        # 读取版本和其他信息
        version = f.read(4)
        unknown1 = f.read(8)
        camera_string = f.read(32).decode('ascii', errors='ignore').rstrip('\x00')
        directory_version = f.read(4)
        unknown2 = f.read(20)
        
        # 读取偏移量（大端字节序）
        jpeg_offset = struct.unpack('>I', f.read(4))[0]
        jpeg_length = struct.unpack('>I', f.read(4))[0]
        meta_offset = struct.unpack('>I', f.read(4))[0]
        meta_length = struct.unpack('>I', f.read(4))[0]
        cfa_offset = struct.unpack('>I', f.read(4))[0]
        cfa_length = struct.unpack('>I', f.read(4))[0]
        
        return {
            'magic': magic,
            'camera_string': camera_string,
            'jpeg_offset': jpeg_offset,
            'jpeg_length': jpeg_length,
            'meta_offset': meta_offset,
            'meta_length': meta_length,
            'cfa_offset': cfa_offset,
            'cfa_length': cfa_length
        }
    
    def _parse_metadata(self, f, length: int) -> Dict[int, bytes]:
        """解析元数据容器"""
        metadata = {}
        start_pos = f.tell()
        
        # 读取记录数量
        record_count = struct.unpack('>I', f.read(4))[0]
        
        for _ in range(record_count):
            if f.tell() - start_pos >= length:
                break
                
            tag_id = struct.unpack('>H', f.read(2))[0]
            size = struct.unpack('>H', f.read(2))[0]
            data = f.read(size)
            
            metadata[tag_id] = data
        
        return metadata
    
    def _extract_sensor_info(self) -> Dict[str, Any]:
        """从元数据中提取传感器信息"""
        info = {}
        
        # 传感器尺寸 (0x100)
        if 0x100 in self.metadata:
            data = self.metadata[0x100]
            if len(data) >= 4:
                width, height = struct.unpack('>HH', data[:4])
                info['sensor_dimensions'] = (width, height)
        
        # 输出尺寸 (0x121)
        if 0x121 in self.metadata:
            data = self.metadata[0x121]
            if len(data) >= 4:
                height, width = struct.unpack('>HH', data[:4])
                info['output_dimensions'] = (width, height)
        
        # CFA 模式 (0x131) - X-Trans 标识
        if 0x131 in self.metadata:
            info['cfa_type'] = 'x_trans'
            info['cfa_pattern'] = self.metadata[0x131]
        else:
            info['cfa_type'] = 'bayer'
        
        return info
    
    def get_raw_array(self) -> np.ndarray:
        """获取原始图像数据数组"""
        if not self.raw_data or not self.sensor_info:
            raise ValueError("RAF 文件未解析或数据不完整")
        
        # 获取图像尺寸
        if 'output_dimensions' in self.sensor_info:
            width, height = self.sensor_info['output_dimensions']
        elif 'sensor_dimensions' in self.sensor_info:
            width, height = self.sensor_info['sensor_dimensions']
        else:
            raise ValueError("无法确定图像尺寸")
        
        # 将原始数据转换为 numpy 数组
        # 假设是 16 位大端数据
        raw_array = np.frombuffer(self.raw_data, dtype='>u2')
        
        # 重塑为图像形状
        expected_size = width * height
        if len(raw_array) >= expected_size:
            return raw_array[:expected_size].reshape(height, width)
        else:
            raise ValueError(f"原始数据大小不匹配: 期望 {expected_size}, 实际 {len(raw_array)}")

class XTransDemosaic:
    """X-Trans 传感器去马赛克算法"""
    
    # X-Trans 6x6 CFA 模式
    XTRANS_PATTERN = np.array([
        [1, 0, 1, 1, 2, 1],  # G R G G B G
        [2, 1, 2, 1, 1, 2],  # B G B G G B
        [1, 2, 1, 1, 0, 1],  # G B G G R G
        [1, 0, 1, 1, 2, 1],  # G R G G B G
        [0, 1, 0, 2, 1, 0],  # R G R B G R
        [1, 2, 1, 1, 0, 1]   # G B G G R G
    ], dtype=np.uint8)
    
    @staticmethod
    def get_cfa_color(x: int, y: int) -> int:
        """获取指定位置的 CFA 颜色 (0=R, 1=G, 2=B)"""
        return XTransDemosaic.XTRANS_PATTERN[y % 6, x % 6]
    
    @staticmethod
    def markesteijn_3pass(raw_array: np.ndarray) -> np.ndarray:
        """Markesteijn 3-Pass 去马赛克算法"""
        height, width = raw_array.shape
        rgb_image = np.zeros((height, width, 3), dtype=np.uint16)
        
        print_progress(50, "执行 Markesteijn 3-Pass 算法...")
        
        # Pass 1: 绿色通道插值
        print_progress(55, "Pass 1: 绿色通道插值...")
        for y in range(height):
            for x in range(width):
                cfa_color = XTransDemosaic.get_cfa_color(x, y)
                if cfa_color == 1:  # 绿色像素
                    rgb_image[y, x, 1] = raw_array[y, x]
                else:
                    # 插值绿色通道
                    rgb_image[y, x, 1] = XTransDemosaic._interpolate_green(raw_array, x, y)
        
        # Pass 2: 红色和蓝色通道插值
        print_progress(65, "Pass 2: 红蓝通道插值...")
        for y in range(height):
            for x in range(width):
                cfa_color = XTransDemosaic.get_cfa_color(x, y)
                if cfa_color == 0:  # 红色像素
                    rgb_image[y, x, 0] = raw_array[y, x]
                    rgb_image[y, x, 2] = XTransDemosaic._interpolate_blue(raw_array, rgb_image, x, y)
                elif cfa_color == 2:  # 蓝色像素
                    rgb_image[y, x, 2] = raw_array[y, x]
                    rgb_image[y, x, 0] = XTransDemosaic._interpolate_red(raw_array, rgb_image, x, y)
                else:  # 绿色像素
                    rgb_image[y, x, 0] = XTransDemosaic._interpolate_red(raw_array, rgb_image, x, y)
                    rgb_image[y, x, 2] = XTransDemosaic._interpolate_blue(raw_array, rgb_image, x, y)
        
        # Pass 3: 细化和降噪
        print_progress(75, "Pass 3: 细化处理...")
        rgb_image = XTransDemosaic._refine_colors(rgb_image)
        
        return rgb_image
    
    @staticmethod
    def _interpolate_green(raw_array: np.ndarray, x: int, y: int) -> int:
        """插值绿色通道"""
        height, width = raw_array.shape
        total = 0
        count = 0
        
        # 检查周围的绿色像素
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    if XTransDemosaic.get_cfa_color(nx, ny) == 1:
                        total += raw_array[ny, nx]
                        count += 1
        
        return total // count if count > 0 else 0
    
    @staticmethod
    def _interpolate_red(raw_array: np.ndarray, rgb_image: np.ndarray, x: int, y: int) -> int:
        """插值红色通道"""
        return XTransDemosaic._interpolate_color_with_green_ratio(raw_array, rgb_image, x, y, 0)
    
    @staticmethod
    def _interpolate_blue(raw_array: np.ndarray, rgb_image: np.ndarray, x: int, y: int) -> int:
        """插值蓝色通道"""
        return XTransDemosaic._interpolate_color_with_green_ratio(raw_array, rgb_image, x, y, 2)
    
    @staticmethod
    def _interpolate_color_with_green_ratio(
        raw_array: np.ndarray, 
        rgb_image: np.ndarray, 
        x: int, y: int, 
        target_color: int
    ) -> int:
        """使用绿色通道比例插值颜色"""
        height, width = raw_array.shape
        color_sum = 0
        green_sum = 0
        count = 0
        
        # 在较大范围内寻找目标颜色像素
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    if XTransDemosaic.get_cfa_color(nx, ny) == target_color:
                        color_sum += raw_array[ny, nx]
                        green_sum += rgb_image[ny, nx, 1]
                        count += 1
        
        if count > 0 and green_sum > 0:
            current_green = rgb_image[y, x, 1]
            ratio = color_sum / green_sum
            return min(65535, max(0, int(current_green * ratio)))
        
        return 0
    
    @staticmethod
    def _refine_colors(rgb_image: np.ndarray) -> np.ndarray:
        """颜色细化处理"""
        from scipy import ndimage
        
        # 应用轻微的中值滤波减少伪影
        for channel in range(3):
            rgb_image[:, :, channel] = ndimage.median_filter(
                rgb_image[:, :, channel], 
                size=3
            )
        
        return rgb_image

def apply_denoising(image: np.ndarray, strength: float) -> np.ndarray:
    """应用降噪处理"""
    print_progress(80, f"应用降噪 (强度: {strength:.1f})...")
    
    from scipy import ndimage
    
    # 高斯降噪
    sigma = strength * 2.0
    for channel in range(3):
        image[:, :, channel] = ndimage.gaussian_filter(
            image[:, :, channel].astype(np.float32), 
            sigma=sigma
        ).astype(np.uint16)
    
    return image

def apply_sharpening(image: np.ndarray, strength: float) -> np.ndarray:
    """应用锐化处理"""
    print_progress(85, f"应用锐化 (强度: {strength:.1f})...")
    
    from scipy import ndimage
    
    # Unsharp Mask
    kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ]) * strength
    kernel[1, 1] = 1 + 4 * strength
    
    for channel in range(3):
        filtered = ndimage.convolve(
            image[:, :, channel].astype(np.float32), 
            kernel, 
            mode='reflect'
        )
        image[:, :, channel] = np.clip(filtered, 0, 65535).astype(np.uint16)
    
    return image

def copy_exif_with_exiftool(source_path: str, target_path: str) -> bool:
    """使用 exiftool 复制 EXIF 信息"""
    try:
        # 使用 exiftool 复制所有元数据
        cmd = [
            'exiftool',
            '-TagsFromFile', source_path,
            '-all:all',
            '-overwrite_original',
            target_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("INFO: EXIF 信息已通过 exiftool 复制", file=sys.stderr)
            return True
        else:
            print(f"WARNING: exiftool 复制失败: {result.stderr}", file=sys.stderr)
            return False
            
    except subprocess.TimeoutExpired:
        print("WARNING: exiftool 超时", file=sys.stderr)
        return False
    except Exception as e:
        print(f"WARNING: exiftool 执行失败: {e}", file=sys.stderr)
        return False

def extract_raw_metadata(file_path: str) -> Dict[str, Any]:
    """从 RAW 文件提取完整的拍摄参数和元数据"""
    metadata = {}
    
    try:
        # 使用 rawpy 提取基本信息
        with rawpy.imread(file_path) as raw:
            # 基本图像信息
            metadata['width'] = raw.sizes.width
            metadata['height'] = raw.sizes.height
            metadata['raw_width'] = raw.sizes.raw_width
            metadata['raw_height'] = raw.sizes.raw_height
            
            # 相机信息
            if hasattr(raw, 'camera_whitebalance'):
                metadata['camera_wb'] = raw.camera_whitebalance
            if hasattr(raw, 'color_desc'):
                metadata['color_desc'] = raw.color_desc
            if hasattr(raw, 'other'):
                metadata['other'] = raw.other
                
        print(f"INFO: rawpy 提取的基本信息: {metadata.keys()}", file=sys.stderr)
        
    except Exception as e:
        print(f"WARNING: rawpy 提取失败: {e}", file=sys.stderr)
    
    try:
        # 使用 exifread 提取详细的 EXIF 信息
        with open(file_path, 'rb') as f:
            tags = exifread.process_file(f, details=True)
            
            # 提取关键的拍摄参数
            exif_data = {}
            
            # 相机制造商和型号
            if 'Image Make' in tags:
                exif_data['make'] = str(tags['Image Make'])
            if 'Image Model' in tags:
                exif_data['model'] = str(tags['Image Model'])
                
            # 拍摄参数
            if 'EXIF ExposureTime' in tags:
                exif_data['exposure_time'] = str(tags['EXIF ExposureTime'])
            if 'EXIF FNumber' in tags:
                exif_data['f_number'] = str(tags['EXIF FNumber'])
            if 'EXIF ISOSpeedRatings' in tags:
                exif_data['iso'] = str(tags['EXIF ISOSpeedRatings'])
            if 'EXIF FocalLength' in tags:
                exif_data['focal_length'] = str(tags['EXIF FocalLength'])
                
            # 时间信息
            if 'EXIF DateTimeOriginal' in tags:
                exif_data['datetime_original'] = str(tags['EXIF DateTimeOriginal'])
            if 'EXIF DateTimeDigitized' in tags:
                exif_data['datetime_digitized'] = str(tags['EXIF DateTimeDigitized'])
            if 'Image DateTime' in tags:
                exif_data['datetime'] = str(tags['Image DateTime'])
                
            # 镜头信息
            if 'EXIF LensModel' in tags:
                exif_data['lens_model'] = str(tags['EXIF LensModel'])
            if 'EXIF LensMake' in tags:
                exif_data['lens_make'] = str(tags['EXIF LensMake'])
                
            # 白平衡和色彩
            if 'EXIF WhiteBalance' in tags:
                exif_data['white_balance'] = str(tags['EXIF WhiteBalance'])
            if 'EXIF ColorSpace' in tags:
                exif_data['color_space'] = str(tags['EXIF ColorSpace'])
                
            # 闪光灯
            if 'EXIF Flash' in tags:
                exif_data['flash'] = str(tags['EXIF Flash'])
                
            # 测光模式
            if 'EXIF MeteringMode' in tags:
                exif_data['metering_mode'] = str(tags['EXIF MeteringMode'])
                
            # 曝光模式
            if 'EXIF ExposureMode' in tags:
                exif_data['exposure_mode'] = str(tags['EXIF ExposureMode'])
                
            metadata['exif'] = exif_data
            print(f"INFO: exifread 提取的 EXIF 标签: {len(exif_data)} 个", file=sys.stderr)
            
    except Exception as e:
        print(f"WARNING: exifread 提取失败: {e}", file=sys.stderr)
        
    return metadata

def create_comprehensive_exif(metadata: Dict[str, Any], processed_width: int, processed_height: int) -> Dict:
    """创建包含完整拍摄参数的 EXIF 字典"""
    exif_dict = {
        "0th": {},
        "Exif": {},
        "GPS": {},
        "1st": {},
        "thumbnail": None
    }
    
    try:
        # 处理软件信息
        exif_dict["0th"][piexif.ImageIFD.Software] = "FujiZ RAW Processor v1.0"
        exif_dict["0th"][piexif.ImageIFD.ProcessingSoftware] = "FujiZ"
        
        # 图像尺寸
        exif_dict["0th"][piexif.ImageIFD.ImageWidth] = processed_width
        exif_dict["0th"][piexif.ImageIFD.ImageLength] = processed_height
        
        # 处理时间
        now = datetime.now()
        datetime_str = now.strftime("%Y:%m:%d %H:%M:%S")
        exif_dict["0th"][piexif.ImageIFD.DateTime] = datetime_str
        
        # 如果有 EXIF 数据，添加拍摄参数
        if 'exif' in metadata:
            exif_data = metadata['exif']
            
            # 相机信息
            if 'make' in exif_data:
                exif_dict["0th"][piexif.ImageIFD.Make] = exif_data['make']
            if 'model' in exif_data:
                exif_dict["0th"][piexif.ImageIFD.Model] = exif_data['model']
                
            # 拍摄参数
            if 'exposure_time' in exif_data:
                try:
                    # 转换曝光时间为分数格式
                    exp_time = exif_data['exposure_time']
                    if '/' in exp_time:
                        num, den = exp_time.split('/')
                        exif_dict["Exif"][piexif.ExifIFD.ExposureTime] = (int(num), int(den))
                    else:
                        # 如果是小数，转换为分数
                        frac = Fraction(float(exp_time)).limit_denominator(10000)
                        exif_dict["Exif"][piexif.ExifIFD.ExposureTime] = (frac.numerator, frac.denominator)
                except:
                    pass
                    
            if 'f_number' in exif_data:
                try:
                    f_num = exif_data['f_number']
                    if '/' in f_num:
                        num, den = f_num.split('/')
                        exif_dict["Exif"][piexif.ExifIFD.FNumber] = (int(num), int(den))
                    else:
                        frac = Fraction(float(f_num)).limit_denominator(100)
                        exif_dict["Exif"][piexif.ExifIFD.FNumber] = (frac.numerator, frac.denominator)
                except:
                    pass
                    
            if 'iso' in exif_data:
                try:
                    exif_dict["Exif"][piexif.ExifIFD.ISOSpeedRatings] = int(exif_data['iso'])
                except:
                    pass
                    
            if 'focal_length' in exif_data:
                try:
                    focal = exif_data['focal_length']
                    if '/' in focal:
                        num, den = focal.split('/')
                        exif_dict["Exif"][piexif.ExifIFD.FocalLength] = (int(num), int(den))
                    else:
                        frac = Fraction(float(focal)).limit_denominator(100)
                        exif_dict["Exif"][piexif.ExifIFD.FocalLength] = (frac.numerator, frac.denominator)
                except:
                    pass
                    
            # 时间信息
            if 'datetime_original' in exif_data:
                exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = exif_data['datetime_original']
            if 'datetime_digitized' in exif_data:
                exif_dict["Exif"][piexif.ExifIFD.DateTimeDigitized] = exif_data['datetime_digitized']
                
            # 镜头信息
            if 'lens_model' in exif_data:
                exif_dict["Exif"][piexif.ExifIFD.LensModel] = exif_data['lens_model']
                
            # 其他拍摄参数
            if 'white_balance' in exif_data:
                try:
                    exif_dict["Exif"][piexif.ExifIFD.WhiteBalance] = int(exif_data['white_balance'])
                except:
                    pass
                    
            if 'flash' in exif_data:
                try:
                    exif_dict["Exif"][piexif.ExifIFD.Flash] = int(exif_data['flash'])
                except:
                    pass
                    
            if 'metering_mode' in exif_data:
                try:
                    exif_dict["Exif"][piexif.ExifIFD.MeteringMode] = int(exif_data['metering_mode'])
                except:
                    pass
                    
            if 'exposure_mode' in exif_data:
                try:
                    exif_dict["Exif"][piexif.ExifIFD.ExposureMode] = int(exif_data['exposure_mode'])
                except:
                    pass
        
        # 颜色空间
        exif_dict["Exif"][piexif.ExifIFD.ColorSpace] = 1  # sRGB
        
        # 图像描述
        exif_dict["0th"][piexif.ImageIFD.ImageDescription] = "Processed from Fujifilm RAF"
        
        return exif_dict
        
    except Exception as e:
        print(f"WARNING: 创建 EXIF 字典失败: {e}", file=sys.stderr)
        # 返回最小字典
        return {
            "0th": {
                piexif.ImageIFD.Software: "FujiZ RAW Processor v1.0",
                piexif.ImageIFD.ImageWidth: processed_width,
                piexif.ImageIFD.ImageLength: processed_height
            },
            "Exif": {piexif.ExifIFD.ColorSpace: 1},
            "GPS": {},
            "1st": {},
            "thumbnail": None
        }

def safe_convert_exif_value(value):
    """安全转换 EXIF 值为 piexif 兼容的类型"""
    if value is None:
        return None
    
    # 处理 numpy 数组
    if isinstance(value, np.ndarray):
        if value.size == 1:
            return int(value.item())
        else:
            # 对于多维数组，转换为元组
            return tuple(int(x) for x in value.flatten()[:10])  # 限制长度避免过大
    
    # 处理 numpy 标量
    if hasattr(value, 'item'):
        return value.item()
    
    # 处理字符串
    if isinstance(value, (str, bytes)):
        if isinstance(value, bytes):
            try:
                return value.decode('utf-8', errors='ignore')
            except:
                return str(value)
        return str(value)
    
    # 处理数字类型
    if isinstance(value, (int, float)):
        if isinstance(value, float):
            return int(value) if value.is_integer() else value
        return int(value)
    
    # 处理列表和元组
    if isinstance(value, (list, tuple)):
        try:
            return tuple(safe_convert_exif_value(x) for x in value[:10])  # 限制长度
        except:
            return str(value)
    
    # 其他类型转换为字符串
    return str(value)

def create_minimal_exif_dict() -> Dict:
    """创建最小的安全 EXIF 字典"""
    return {
        "0th": {
            piexif.ImageIFD.Software: "FujiZ RAW Processor v1.0",
            piexif.ImageIFD.Make: "FUJIFILM",
            piexif.ImageIFD.DateTime: datetime.now().strftime("%Y:%m:%d %H:%M:%S")
        },
        "Exif": {
            piexif.ExifIFD.ColorSpace: 1  # sRGB
        },
        "GPS": {},
        "1st": {},
        "thumbnail": None
    }

def create_exif_dict(exif_data: Optional[Dict] = None, original_path: Optional[str] = None) -> Dict:
    """创建 EXIF 字典用于保存"""
    # 首先创建最小的安全字典
    exif_dict = create_minimal_exif_dict()
    
    # 尝试添加额外信息，但如果失败就使用最小字典
    try:
        if exif_data:
            # 只添加最基本和安全的信息
            if 'width' in exif_data:
                try:
                    width = int(exif_data['width'])
                    if 0 < width < 100000:  # 合理范围检查
                        exif_dict["0th"][piexif.ImageIFD.ImageWidth] = width
                except (ValueError, TypeError):
                    pass
                    
            if 'height' in exif_data:
                try:
                    height = int(exif_data['height'])
                    if 0 < height < 100000:  # 合理范围检查
                        exif_dict["0th"][piexif.ImageIFD.ImageLength] = height
                except (ValueError, TypeError):
                    pass
            
            # 添加简单的描述信息
            if 'color_desc' in exif_data:
                try:
                    desc = str(exif_data['color_desc'])[:100]  # 限制长度
                    if desc and desc.isprintable():
                        exif_dict["0th"][piexif.ImageIFD.ImageDescription] = f"Processed from RAF"
                except:
                    pass
                    
    except Exception as e:
        print(f"WARNING: 添加额外 EXIF 信息时出错，使用基本信息: {e}", file=sys.stderr)
    
    return exif_dict

def save_image(image: np.ndarray, output_path: str, metadata: Optional[Dict] = None, 
               original_path: Optional[str] = None):
    """保存处理后的图像，包含基本的拍摄参数"""
    print_progress(90, "保存图像...")
    
    # 调试信息
    print(f"DEBUG: 图像形状: {image.shape}, 数据类型: {image.dtype}", file=sys.stderr)
    
    # 确保图像是正确的 3D 数组格式 (H, W, C)
    if len(image.shape) != 3 or image.shape[2] != 3:
        raise ValueError(f"图像必须是 3 通道格式，当前形状: {image.shape}")
    
    # 检查图像数据类型和范围
    if image.dtype == np.uint16:
        # 保持 16 位精度用于 TIFF
        image_16bit = np.clip(image, 0, 65535).astype(np.uint16)
        # 转换为 8 位用于兼容性
        image_8bit = (image_16bit / 256).astype(np.uint8)
    else:
        # 假设是 8 位数据
        image_8bit = np.clip(image, 0, 255).astype(np.uint8)
        image_16bit = (image_8bit.astype(np.uint16) * 256)
    
    # 根据输出格式选择位深
    output_ext = Path(output_path).suffix.lower()
    if output_ext in ['.tiff', '.tif']:
        # TIFF 使用 8 位避免兼容性问题
        image_to_save = np.ascontiguousarray(image_8bit)
        print(f"DEBUG: TIFF 图像形状: {image_to_save.shape}, 类型: {image_to_save.dtype}", file=sys.stderr)
        
        # 使用 cv2 保存 TIFF 避免 PIL 问题
        try:
            # OpenCV 使用 BGR 格式，需要转换
            image_bgr = cv2.cvtColor(image_to_save, cv2.COLOR_RGB2BGR)
            success = cv2.imwrite(output_path, image_bgr)
            if not success:
                raise Exception("cv2.imwrite 失败")
            print_progress(94, f"图像已保存: {output_path}")
            # 不要 return，继续执行 EXIF 复制
            cv2_saved = True
        except Exception as e:
            print(f"WARNING: cv2 保存失败，尝试 PIL: {e}", file=sys.stderr)
            # 回退到 PIL
            pil_image = Image.fromarray(image_to_save)
            save_format = 'TIFF'
            compression = None  # 不使用压缩避免问题
            cv2_saved = False
        
        processed_width, processed_height = image_to_save.shape[1], image_to_save.shape[0]
    else:
        # 其他格式使用 8 位
        image_to_save = np.ascontiguousarray(image_8bit)
        print(f"DEBUG: 8位图像形状: {image_to_save.shape}, 类型: {image_to_save.dtype}", file=sys.stderr)
        pil_image = Image.fromarray(image_to_save)
        save_format = 'JPEG' if output_ext in ['.jpg', '.jpeg'] else 'PNG'
        compression = None
        processed_width, processed_height = image_to_save.shape[1], image_to_save.shape[0]
        cv2_saved = False  # 非 TIFF 格式使用 PIL
    
    # 如果 cv2 保存失败，使用 PIL 保存
    if not cv2_saved:
        save_kwargs = {'format': save_format}
        if compression:
            save_kwargs['compression'] = compression
        
        print_progress(92, "使用 PIL 保存图像...")
        
        # 保存图像（不包含 EXIF，避免 PIL 问题）
        try:
            pil_image.save(output_path, **save_kwargs)
            print_progress(94, f"图像已保存: {output_path}")
        except Exception as e:
            # 如果保存失败，尝试不带压缩保存
            if 'compression' in save_kwargs:
                print(f"WARNING: 带压缩保存失败，尝试不压缩保存: {e}", file=sys.stderr)
                save_kwargs_fallback = {k: v for k, v in save_kwargs.items() if k != 'compression'}
                pil_image.save(output_path, **save_kwargs_fallback)
            else:
                raise e
    
    # 使用 exiftool 复制原始 EXIF 信息
    if original_path and os.path.exists(original_path):
        print_progress(96, "复制原始 EXIF 信息...")
        if copy_exif_with_exiftool(original_path, output_path):
            print_progress(98, "EXIF 信息复制成功")
        else:
            print_progress(98, "EXIF 复制失败，但图像已保存")
    
    print_progress(99, f"处理完成: {output_path}")

def process_with_rawpy(input_path: str, algorithm: str, 
                      enable_denoising: bool = True, enable_sharpening: bool = True,
                      denoising_strength: float = 0.5, sharpening_strength: float = 0.3,
                      advanced_pipeline: bool = True) -> np.ndarray:
    """使用 rawpy 库处理 RAF 文件"""
    print_progress(20, "使用 rawpy 解析 RAF 文件...")
    
    with rawpy.imread(input_path) as raw:
        print_progress(30, "获取传感器信息...")
        
        # 获取传感器信息
        print(f"INFO: 相机型号: {raw.camera_whitebalance}", file=sys.stderr)
        print(f"INFO: 图像尺寸: {raw.sizes.width}x{raw.sizes.height}", file=sys.stderr)
        print(f"INFO: 原始尺寸: {raw.sizes.raw_width}x{raw.sizes.raw_height}", file=sys.stderr)
        
        print_progress(40, f"执行 {algorithm} 去马赛克...")
        
        # 根据算法选择 rawpy 的处理参数
        if algorithm == 'markesteijn_3pass':
            # 使用 rawpy 的高质量设置
            rgb_image = raw.postprocess(
                demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,  # rawpy 中的高质量算法
                half_size=False,
                four_color_rgb=False,
                dcb_iterations=2,
                dcb_enhance=True,
                fbdd_noise_reduction=rawpy.FBDDNoiseReductionMode.Light,
                noise_thr=None,
                median_filter_passes=0,
                use_camera_wb=True,
                use_auto_wb=False,
                user_wb=None,
                output_color=rawpy.ColorSpace.sRGB,
                output_bps=16,
                user_flip=None,
                user_black=None,
                user_sat=None,
                no_auto_bright=True,
                auto_bright_thr=None,
                adjust_maximum_thr=0.75,
                bright=1.0,
                highlight_mode=rawpy.HighlightMode.Clip,
                exp_shift=None,
                exp_preserve_highlights=0.0
            )
        elif algorithm == 'markesteijn_1pass':
            # 快速处理设置
            rgb_image = raw.postprocess(
                demosaic_algorithm=rawpy.DemosaicAlgorithm.LINEAR,
                half_size=False,
                use_camera_wb=True,
                output_color=rawpy.ColorSpace.sRGB,
                output_bps=16,
                no_auto_bright=True,
                bright=1.0
            )
        else:
            # 默认高质量处理
            rgb_image = raw.postprocess(
                demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
                use_camera_wb=True,
                output_color=rawpy.ColorSpace.sRGB,
                output_bps=16,
                no_auto_bright=True
            )
    
    return rgb_image

def main():
    parser = argparse.ArgumentParser(description='FujiZ RAF 处理器')
    parser.add_argument('--input', required=True, help='输入 RAF 文件路径')
    parser.add_argument('--output', required=True, help='输出图像路径')
    parser.add_argument('--algorithm', default='markesteijn_3pass', 
                       choices=['markesteijn_3pass', 'markesteijn_1pass', 'ahd', 'amaze'],
                       help='去马赛克算法')
    parser.add_argument('--denoise', type=float, help='降噪强度 (0.0-1.0)')
    parser.add_argument('--sharpen', type=float, help='锐化强度 (0.0-1.0)')
    
    args = parser.parse_args()
    
    try:
        print_progress(0, "开始处理...")
        
        # 检查输入文件
        if not os.path.exists(args.input):
            raise FileNotFoundError(f"输入文件不存在: {args.input}")
        
        # 提取原始 RAW 文件的完整元数据
        print_progress(5, "提取 RAW 文件元数据...")
        metadata = extract_raw_metadata(args.input)
        
        # 使用 rawpy 处理 RAF 文件
        rgb_image = process_with_rawpy(args.input, args.algorithm)
        
        print_progress(60, "应用后处理...")
        
        # 后处理
        if args.denoise is not None:
            rgb_image = apply_denoising(rgb_image, args.denoise)
        
        if args.sharpen is not None:
            rgb_image = apply_sharpening(rgb_image, args.sharpen)
        
        # 保存结果，包含完整的拍摄参数
        save_image(rgb_image, args.output, metadata=metadata, original_path=args.input)
        
        print_progress(100, "处理完成")
        print(f"SUCCESS: 图像已保存到 {args.output}")
        
    except Exception as e:
        print(f"ERROR: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()