#!/usr/bin/env python3
"""
测试 FujiZ Python 后端功能
"""

import sys
import os
import numpy as np
from PIL import Image

def create_test_image():
    """创建一个测试图像来验证处理管道"""
    print("PROGRESS:10:创建测试图像...")
    
    # 创建一个简单的彩色测试图像
    width, height = 800, 600
    image = np.zeros((height, width, 3), dtype=np.uint8)
    
    # 创建渐变效果
    for y in range(height):
        for x in range(width):
            image[y, x, 0] = int((x / width) * 255)  # 红色渐变
            image[y, x, 1] = int((y / height) * 255)  # 绿色渐变
            image[y, x, 2] = int(((x + y) / (width + height)) * 255)  # 蓝色渐变
    
    print("PROGRESS:50:应用处理效果...")
    
    # 模拟一些处理效果
    # 添加一些噪点
    noise = np.random.randint(-20, 20, (height, width, 3))
    image = np.clip(image.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    
    print("PROGRESS:80:准备保存...")
    
    return image

def main():
    if len(sys.argv) < 3:
        print("用法: python test_processor.py <输出路径> [算法]")
        sys.exit(1)
    
    output_path = sys.argv[1]
    algorithm = sys.argv[2] if len(sys.argv) > 2 else "test"
    
    try:
        print("PROGRESS:0:开始测试处理...")
        
        # 创建测试图像
        test_image = create_test_image()
        
        print("PROGRESS:90:保存图像...")
        
        # 保存图像
        pil_image = Image.fromarray(test_image, mode='RGB')
        pil_image.save(output_path, format='TIFF', compression='lzw')
        
        print("PROGRESS:100:测试完成")
        print(f"SUCCESS: 测试图像已保存到 {output_path}")
        
    except Exception as e:
        print(f"ERROR: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()