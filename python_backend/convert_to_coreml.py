#!/usr/bin/env python3
"""
将预训练的 DnCNN PyTorch 模型转换为 Core ML 格式
"""

import torch
import torch.nn as nn
import coremltools as ct
import numpy as np
from typing import Optional
import argparse
import os

class DnCNN(nn.Module):
    """DnCNN 网络架构"""
    def __init__(self, channels=1, num_of_layers=17):
        super(DnCNN, self).__init__()
        kernel_size = 3
        padding = 1
        features = 64
        layers = []
        
        # 第一层
        layers.append(nn.Conv2d(in_channels=channels, out_channels=features, 
                               kernel_size=kernel_size, padding=padding, bias=False))
        layers.append(nn.ReLU(inplace=True))
        
        # 中间层
        for _ in range(num_of_layers-2):
            layers.append(nn.Conv2d(in_channels=features, out_channels=features, 
                                   kernel_size=kernel_size, padding=padding, bias=False))
            layers.append(nn.BatchNorm2d(features))
            layers.append(nn.ReLU(inplace=True))
        
        # 最后一层
        layers.append(nn.Conv2d(in_channels=features, out_channels=channels, 
                               kernel_size=kernel_size, padding=padding, bias=False))
        
        self.dncnn = nn.Sequential(*layers)
        
    def forward(self, x):
        noise = self.dncnn(x)
        return x - noise  # 残差学习

def download_pretrained_model(model_path: str) -> bool:
    """下载预训练模型"""
    try:
        import urllib.request
        
        # 使用一个可用的 DnCNN 模型 URL
        model_url = "https://github.com/cszn/DnCNN/raw/master/TrainingCodes/DnCNN_pytorch/models/DnCNN_25.pth"
        
        print(f"正在下载预训练模型到 {model_path}...")
        urllib.request.urlretrieve(model_url, model_path)
        print("模型下载完成！")
        return True
        
    except Exception as e:
        print(f"模型下载失败: {e}")
        print("将创建一个随机初始化的模型用于演示...")
        return False

def convert_pytorch_to_coreml(
    pytorch_model_path: str,
    output_path: str,
    input_shape: tuple = (1, 1, 512, 512)
) -> bool:
    """将 PyTorch 模型转换为 Core ML"""
    
    try:
        print("加载 PyTorch 模型...")
        
        # 创建模型实例
        model = DnCNN(channels=1, num_of_layers=17)
        
        # 加载预训练权重
        if os.path.exists(pytorch_model_path):
            state_dict = torch.load(pytorch_model_path, map_location='cpu')
            model.load_state_dict(state_dict)
            print("预训练权重加载成功！")
        else:
            print("警告：未找到预训练权重，使用随机初始化")
        
        # 设置为评估模式
        model.eval()
        
        print("转换为 Core ML 格式...")
        
        # 创建示例输入
        example_input = torch.randn(*input_shape)
        
        # 追踪模型
        traced_model = torch.jit.trace(model, example_input)
        
        # 转换为 Core ML（简化版本）
        coreml_model = ct.convert(
            traced_model,
            inputs=[ct.TensorType(
                name="input_image",
                shape=input_shape
            )],
            compute_units=ct.ComputeUnit.ALL  # 支持 GPU 加速
        )
        
        # 添加模型元数据
        coreml_model.short_description = "DnCNN 图像降噪模型"
        coreml_model.author = "FujiZ - 基于 DnCNN 论文实现"
        coreml_model.license = "MIT"
        coreml_model.version = "1.0"
        
        # 保存模型
        coreml_model.save(output_path)
        print(f"Core ML 模型保存成功: {output_path}")
        
        # 验证模型
        print("验证模型...")
        test_input = np.random.randn(*input_shape).astype(np.float32)
        
        # PyTorch 推理
        with torch.no_grad():
            pytorch_output = model(torch.from_numpy(test_input)).numpy()
        
        # Core ML 推理
        coreml_output = coreml_model.predict({"input_image": test_input})
        
        # 获取输出（Core ML 的输出键可能不同）
        output_key = list(coreml_output.keys())[0]
        coreml_result = coreml_output[output_key]
        
        # 比较输出
        diff = np.abs(pytorch_output - coreml_result).mean()
        print(f"PyTorch vs Core ML 输出差异: {diff:.6f}")
        
        if diff < 1e-4:
            print("✅ 模型转换验证成功！")
            return True
        else:
            print("⚠️ 模型输出存在较大差异，请检查转换过程")
            return False
            
    except Exception as e:
        print(f"模型转换失败: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="转换 DnCNN 模型为 Core ML 格式")
    parser.add_argument("--pytorch_model", type=str, default="dncnn_25.pth",
                       help="PyTorch 模型文件路径")
    parser.add_argument("--output", type=str, default="../FujiZ/DnCNN.mlmodel",
                       help="输出的 Core ML 模型路径")
    parser.add_argument("--download", action="store_true",
                       help="自动下载预训练模型")
    parser.add_argument("--input_size", type=int, default=512,
                       help="输入图像尺寸")
    
    args = parser.parse_args()
    
    print("🚀 DnCNN 模型转换工具")
    print("=" * 50)
    
    # 下载模型（如果需要）
    if args.download or not os.path.exists(args.pytorch_model):
        if not download_pretrained_model(args.pytorch_model):
            return
    
    # 转换模型
    input_shape = (1, 1, args.input_size, args.input_size)
    success = convert_pytorch_to_coreml(
        args.pytorch_model,
        args.output,
        input_shape
    )
    
    if success:
        print("\n🎉 转换完成！")
        print(f"Core ML 模型已保存到: {args.output}")
        print("\n使用说明:")
        print("1. 将生成的 .mlmodel 文件拖拽到 Xcode 项目中")
        print("2. Xcode 会自动编译为 .mlmodelc 格式")
        print("3. 在 Swift 代码中使用 CNNProcessor 类")
    else:
        print("\n❌ 转换失败，请检查错误信息")

if __name__ == "__main__":
    main()