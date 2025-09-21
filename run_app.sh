#!/bin/bash

# FujiZ 应用启动脚本

echo "🚀 启动 FujiZ RAW 处理器..."

# 检查 Python 环境
if [ ! -f "python_backend/venv/bin/python" ]; then
    echo "❌ Python 虚拟环境未找到，正在创建..."
    python3 -m venv python_backend/venv
    source python_backend/venv/bin/activate
    pip install -r python_backend/requirements.txt
fi

# 构建应用
echo "🔨 构建应用..."
xcodebuild -project FujiZ.xcodeproj -scheme FujiZ -configuration Debug build

if [ $? -eq 0 ]; then
    echo "✅ 构建成功！"
    echo "🎯 启动应用..."
    
    # 查找构建产物
    BUILD_DIR=$(find ~/Library/Developer/Xcode/DerivedData -name "FujiZ.app" -type d 2>/dev/null | head -1)
    
    if [ -n "$BUILD_DIR" ]; then
        open "$BUILD_DIR"
        echo "📱 FujiZ 应用已启动！"
    else
        echo "❌ 未找到构建的应用"
    fi
else
    echo "❌ 构建失败"
    exit 1
fi