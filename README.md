# FujiZ - Fujifilm RAW Processor

一个专为 Fujifilm RAW 文件设计的 macOS 应用，采用 **Swift UI + Python 后端** 架构，提供高质量的 RAF 文件解析和去马赛克处理。

## 架构特色

- **🎨 Swift UI 前端**: 原生 macOS 界面，流畅的用户体验
- **🐍 Python 后端**: 强大的图像处理能力，丰富的科学计算库
- **🔗 进程间通信**: 安全高效的前后端数据交换
- **📦 一体化部署**: 内置 Python 虚拟环境，无需额外配置

## 特性

- **完整的 RAF 文件支持**: 基于 rawpy 库的专业 RAF 解析
- **X-Trans 传感器优化**: 专门针对 Fujifilm X-Trans 传感器的去马赛克算法
- **多种处理算法**: 支持 Markesteijn、AHD、AMaZE 等多种去马赛克算法
- **现代 macOS 界面**: 使用 SwiftUI 构建的原生 macOS 应用
- **实时处理**: 高效的图像处理管道和进度反馈
- **参数调节**: 实时调整降噪、锐化等处理参数

## 技术亮点

### RAF 文件解析
- 完整支持 RAF 文件格式规范
- 提取嵌入的 JPEG 预览、元数据和原始 CFA 数据
- 支持压缩和未压缩的 RAF 文件

### X-Trans 去马赛克
- 实现了针对 6x6 X-Trans CFA 模式的专用算法
- Markesteijn 3-Pass 算法提供最高质量的细节渲染
- 有效避免"蠕虫"伪影，媲美 Capture One 的处理质量

### 后处理管道
- 智能降噪算法
- 自适应锐化处理
- 16位精度的颜色处理

## 系统要求

- macOS 14.0 或更高版本
- Xcode 15.0 或更高版本
- Python 3.8 或更高版本

## 快速开始

```bash
# 克隆项目
git clone <repository-url>
cd FujiZ

# 一键启动（自动设置环境并运行）
./run_app.sh
```

## 手动构建

```bash
# 1. 设置 Python 环境
python3 -m venv python_backend/venv
source python_backend/venv/bin/activate
pip install -r python_backend/requirements.txt

# 2. 构建 macOS 应用
xcodebuild -project FujiZ.xcodeproj -scheme FujiZ build

# 3. 运行应用
open ~/Library/Developer/Xcode/DerivedData/FujiZ-*/Build/Products/Debug/FujiZ.app
```

## 项目结构

```
FujiZ/
├── FujiZ/                      # Swift macOS 应用
│   ├── FujiZApp.swift          # 应用入口
│   ├── ContentView.swift       # 主界面
│   ├── PythonRAWProcessor.swift # Python 桥接
│   └── FujiZ.entitlements     # 应用权限
├── python_backend/             # Python 后端
│   ├── raf_processor.py        # 主处理脚本
│   ├── requirements.txt        # Python 依赖
│   └── venv/                   # 虚拟环境
├── FujiZ.xcodeproj/           # Xcode 项目
├── run_app.sh                 # 启动脚本
└── README.md
```

## 算法说明

### X-Trans CFA 模式
Fujifilm X-Trans 传感器使用独特的 6x6 像素排列模式，与传统的 2x2 Bayer 模式不同：

```
G R G G B G
B G B G G B  
G B G G R G
G R G G B G
R G R B G R
G B G G R G
```

### 去马赛克算法

1. **Markesteijn 3-Pass**: 最高质量，三次迭代处理
2. **Markesteijn 1-Pass**: 快速版本，适合实时处理
3. **AHD**: 自适应同质性导向算法
4. **AMaZE**: 混叠最小化和锯齿消除算法

## 性能优化

- 多线程处理支持
- 内存高效的数据结构
- 针对 X-Trans 传感器的专用优化
- 渐进式处理和进度反馈

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！