#!/usr/bin/env python3
"""
简化的 CNN 演示 - 创建一个基本的图像处理模型
"""

import torch
import torch.nn as nn
import numpy as np
from PIL import Image
import argparse
import os

class SimpleDenoisingCNN(nn.Module):
    """简化的图像降噪 CNN"""
    def __init__(self):
        super(SimpleDenoisingCNN, self).__init__()
        
        # 编码器
        self.encoder = nn.Sequential(
            nn.Conv2d(3, 32, 3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 64, 3, padding=1),
            nn.ReLU(inplace=True),
        )
        
        # 解码器
        self.decoder = nn.Sequential(
            nn.Conv2d(64, 32, 3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 3, 3, padding=1),
            nn.Sigmoid()  # 输出 0-1 范围
        )
        
    def forward(self, x):
        # 编码
        encoded = self.encoder(x)
        # 解码
        decoded = self.decoder(encoded)
        return decoded

def create_demo_model():
    """创建演示模型"""
    print("创建简化的 CNN 模型...")
    model = SimpleDenoisingCNN()
    model.eval()
    return model

def test_model_with_image(model, image_path=None):
    """使用真实图像测试模型"""
    if image_path and os.path.exists(image_path):
        print(f"使用图像文件: {image_path}")
        # 加载真实图像
        img = Image.open(image_path).convert('RGB')
        img = img.resize((256, 256))
        img_array = np.array(img) / 255.0
        input_tensor = torch.from_numpy(img_array).permute(2, 0, 1).unsqueeze(0).float()
    else:
        print("使用随机测试图像...")
        # 创建随机测试图像
        input_tensor = torch.randn(1, 3, 256, 256)
    
    print(f"输入图像形状: {input_tensor.shape}")
    
    # 模型推理
    with torch.no_grad():
        output = model(input_tensor)
    
    print(f"输出图像形状: {output.shape}")
    print(f"输出值范围: {output.min().item():.3f} - {output.max().item():.3f}")
    
    return input_tensor, output

def save_demo_images(input_tensor, output_tensor, prefix="demo"):
    """保存演示图像"""
    # 转换为 PIL 图像并保存
    def tensor_to_pil(tensor):
        # 确保值在 0-1 范围内
        tensor = torch.clamp(tensor, 0, 1)
        # 转换为 numpy
        np_img = tensor.squeeze(0).permute(1, 2, 0).numpy()
        # 转换为 0-255 范围
        np_img = (np_img * 255).astype(np.uint8)
        return Image.fromarray(np_img)
    
    # 保存输入图像
    input_pil = tensor_to_pil(input_tensor)
    input_path = f"{prefix}_input.png"
    input_pil.save(input_path)
    print(f"输入图像保存到: {input_path}")
    
    # 保存输出图像
    output_pil = tensor_to_pil(output_tensor)
    output_path = f"{prefix}_output.png"
    output_pil.save(output_path)
    print(f"输出图像保存到: {output_path}")
    
    return input_path, output_path

def export_to_onnx(model, output_path="simple_cnn.onnx"):
    """导出为 ONNX 格式（更通用）"""
    try:
        print("导出为 ONNX 格式...")
        dummy_input = torch.randn(1, 3, 256, 256)
        
        torch.onnx.export(
            model,
            dummy_input,
            output_path,
            export_params=True,
            opset_version=11,
            do_constant_folding=True,
            input_names=['input'],
            output_names=['output'],
            dynamic_axes={
                'input': {0: 'batch_size'},
                'output': {0: 'batch_size'}
            }
        )
        print(f"ONNX 模型保存到: {output_path}")
        return True
    except Exception as e:
        print(f"ONNX 导出失败: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="简化的 CNN 演示")
    parser.add_argument("--image", type=str, help="测试图像路径")
    parser.add_argument("--export_onnx", action="store_true", help="导出 ONNX 模型")
    
    args = parser.parse_args()
    
    print("🎨 简化 CNN 图像处理演示")
    print("=" * 40)
    
    # 创建模型
    model = create_demo_model()
    
    # 测试模型
    input_tensor, output_tensor = test_model_with_image(model, args.image)
    
    # 保存演示图像
    save_demo_images(input_tensor, output_tensor)
    
    # 导出模型（如果需要）
    if args.export_onnx:
        export_to_onnx(model)
    
    print("\n✅ 演示完成！")
    print("这个简化的 CNN 模型展示了基本的图像处理流程。")
    print("在实际应用中，你可以：")
    print("1. 使用预训练的权重")
    print("2. 针对特定任务进行微调")
    print("3. 集成到 Swift 应用中")

if __name__ == "__main__":
    main()