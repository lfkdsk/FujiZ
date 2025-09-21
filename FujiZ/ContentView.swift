import SwiftUI
import AppKit
import UniformTypeIdentifiers

enum ImageFormat {
    case jpeg, png, tiff
}

struct ContentView: View {
    @State private var selectedFile: URL?
    @State private var processedImage: NSImage?
    @State private var isProcessing = false
    @State private var processingProgress: Double = 0.0
    @State private var processingStatus = "就绪"
    @State private var pythonProcessor = PythonRAWProcessor()
    @State private var imageEnhancer = ImageEnhancer()
    @State private var enableAIEnhancement = false
    @State private var showingSavePanel = false
    @State private var originalProcessedImage: NSImage? // 保存原始处理结果（未经AI增强）
    
    // 处理参数
    @State private var selectedAlgorithm = "markesteijn_3pass"
    @State private var enableDenoising = true
    @State private var enableSharpening = true
    @State private var denoisingStrength: Double = 0.5
    @State private var sharpeningStrength: Double = 0.3
    
    let algorithms = [
        "markesteijn_3pass": "Markesteijn 3-Pass (最高质量)",
        "markesteijn_1pass": "Markesteijn 1-Pass (快速)",
        "ahd": "AHD (自适应)",
        "amaze": "AMaZE (平衡)"
    ]
    
    var body: some View {
        HSplitView {
            // 左侧控制面板
            VStack(alignment: .leading, spacing: 20) {
                // 标题
                VStack(alignment: .leading, spacing: 4) {
                    Text("FujiZ")
                        .font(.largeTitle)
                        .fontWeight(.bold)
                    Text("Fujifilm RAW 处理器")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
                
                Divider()
                
                // 文件选择
                GroupBox("文件") {
                    VStack(alignment: .leading, spacing: 12) {
                        Button("选择 RAF 文件...") {
                            selectRAFFile()
                        }
                        .buttonStyle(.borderedProminent)
                        
                        if let selectedFile = selectedFile {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("已选择:")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                                Text(selectedFile.lastPathComponent)
                                    .font(.caption)
                                    .fontWeight(.medium)
                                Text(formatFileSize(selectedFile))
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                }
                
                // 处理参数
                GroupBox("处理参数") {
                    VStack(alignment: .leading, spacing: 12) {
                        // 算法选择
                        VStack(alignment: .leading, spacing: 4) {
                            Text("去马赛克算法")
                                .font(.caption)
                                .foregroundColor(.secondary)
                            Picker("算法", selection: $selectedAlgorithm) {
                                ForEach(algorithms.keys.sorted(), id: \.self) { key in
                                    Text(algorithms[key] ?? key).tag(key)
                                }
                            }
                            .pickerStyle(.menu)
                        }
                        
                        // 降噪设置
                        VStack(alignment: .leading, spacing: 4) {
                            Toggle("启用降噪", isOn: $enableDenoising)
                            if enableDenoising {
                                HStack {
                                    Text("强度")
                                        .font(.caption)
                                    Slider(value: $denoisingStrength, in: 0...1)
                                    Text("\(Int(denoisingStrength * 100))%")
                                        .font(.caption)
                                        .frame(width: 30)
                                }
                            }
                        }
                        
                        // 锐化设置
                        VStack(alignment: .leading, spacing: 4) {
                            Toggle("启用锐化", isOn: $enableSharpening)
                            if enableSharpening {
                                HStack {
                                    Text("强度")
                                        .font(.caption)
                                    Slider(value: $sharpeningStrength, in: 0...1)
                                    Text("\(Int(sharpeningStrength * 100))%")
                                        .font(.caption)
                                        .frame(width: 30)
                                }
                            }
                        }
                    }
                }
                
                // AI 增强选项
                GroupBox("AI 图像增强") {
                    VStack(alignment: .leading, spacing: 8) {
                        Toggle("启用 AI 增强", isOn: $enableAIEnhancement)
                        
                        if enableAIEnhancement {
                            VStack(alignment: .leading, spacing: 4) {
                                Text("包含以下功能：")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                                
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack {
                                        Image(systemName: "wand.and.stars")
                                            .foregroundColor(.purple)
                                        Text("• 自动白平衡 • HDR 色调映射")
                                            .font(.caption)
                                    }
                                    HStack {
                                        Image(systemName: "face.smiling")
                                            .foregroundColor(.pink)
                                        Text("• 人像磨皮 • 智能降噪")
                                            .font(.caption)
                                    }
                                    HStack {
                                        Image(systemName: "camera.filters")
                                            .foregroundColor(.orange)
                                        Text("• 胶片风格 • 自适应锐化")
                                            .font(.caption)
                                    }
                                }
                                .foregroundColor(.secondary)
                            }
                        }
                    }
                }
                
                // 处理按钮
                VStack(spacing: 8) {
                    Button("处理图像") {
                        processImage()
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(selectedFile == nil || isProcessing || !pythonProcessor.isReady)
                    
                    // 保存按钮组
                VStack(spacing: 4) {
                    Button(action: saveProcessedImage) {
                        HStack {
                            Image(systemName: "square.and.arrow.down")
                            Text("保存处理后图片")
                        }
                        .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .disabled(processedImage == nil || isProcessing)
                    
                    Button(action: saveOriginalImage) {
                        HStack {
                            Image(systemName: "doc.badge.plus")
                            Text("保存原图 (TIFF)")
                        }
                        .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .disabled(originalProcessedImage == nil || isProcessing)
                }
                    
                    Button("测试 Python 通信") {
                        testPythonCommunication()
                    }
                    .buttonStyle(.bordered)
                    .disabled(isProcessing)
                    
                    if isProcessing {
                        VStack(spacing: 4) {
                            ProgressView(value: processingProgress, total: 1.0)
                                .progressViewStyle(.linear)
                            Text(processingStatus)
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }
                
                Spacer()
                
                // 状态信息
                GroupBox("系统信息") {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Python: \(pythonProcessor.pythonVersion)")
                            .font(.caption)
                        Text("状态: \(pythonProcessor.isReady ? "就绪" : "未就绪")")
                            .font(.caption)
                            .foregroundColor(pythonProcessor.isReady ? .green : .red)
                    }
                }
            }
            .padding()
            .frame(minWidth: 320, maxWidth: 400)
            
            // 右侧图像显示区域
            VStack {
                if let processedImage = processedImage {
                    GeometryReader { geometry in
                        ScrollView([.horizontal, .vertical]) {
                            Image(nsImage: processedImage)
                                .resizable()
                                .aspectRatio(contentMode: .fit)
                                .frame(
                                    maxWidth: geometry.size.width,
                                    maxHeight: geometry.size.height
                                )
                        }
                    }
                } else {
                    VStack(spacing: 16) {
                        Image(systemName: "photo.on.rectangle")
                            .font(.system(size: 64))
                            .foregroundColor(.secondary)
                        
                        VStack(spacing: 4) {
                            Text("选择 RAF 文件开始处理")
                                .font(.headline)
                                .foregroundColor(.secondary)
                            Text("支持 Fujifilm X-Trans 和 Bayer 传感器")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }
            }
            .frame(minWidth: 500)
        }
        .frame(minWidth: 900, minHeight: 600)
        .onAppear {
            pythonProcessor.initialize()
        }
    }
    
    // MARK: - 私有方法
    
    private func selectRAFFile() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [UTType(filenameExtension: "raf")!]
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.canChooseFiles = true
        panel.title = "选择 Fujifilm RAF 文件"
        
        if panel.runModal() == .OK {
            selectedFile = panel.url
        }
    }
    
    private func processImage() {
        guard let selectedFile = selectedFile else { return }
        
        isProcessing = true
        processingProgress = 0.0
        processingStatus = "开始处理..."
        
        Task {
            do {
                let parameters = ProcessingParameters(
                    algorithm: selectedAlgorithm,
                    enableDenoising: enableDenoising,
                    enableSharpening: enableSharpening,
                    denoisingStrength: denoisingStrength,
                    sharpeningStrength: sharpeningStrength
                )
                
                let result = try await pythonProcessor.processRAFFile(
                    url: selectedFile,
                    parameters: parameters
                ) { progress, status in
                    await MainActor.run {
                        processingProgress = progress * 0.7
                        processingStatus = status
                    }
                }
                
                // 保存原始处理结果
                await MainActor.run {
                    originalProcessedImage = result
                }
                
                var finalImage = result
                
                // 如果启用了 AI 增强，进行后处理
                if enableAIEnhancement {
                    await MainActor.run {
                        processingStatus = "AI 图像增强中..."
                    }
                    
                    let enhancementParams = ImageEnhancer.EnhancementParameters()
                    
                    finalImage = try await imageEnhancer.enhanceImage(
                        result,
                        parameters: enhancementParams
                    ) { progress, status in
                        await MainActor.run {
                            processingProgress = 0.7 + progress * 0.3  // AI 增强占 30%
                            processingStatus = status
                        }
                    }
                }
                
                let resultImage = finalImage
                await MainActor.run {
                    processedImage = resultImage
                    isProcessing = false
                    processingStatus = enableAIEnhancement ? "AI 增强完成" : "处理完成"
                }
                
            } catch {
                await MainActor.run {
                    isProcessing = false
                    processingStatus = "处理失败: \(error.localizedDescription)"
                }
            }
        }
    }
    
    private func formatFileSize(_ url: URL) -> String {
        do {
            let resources = try url.resourceValues(forKeys: [.fileSizeKey])
            if let fileSize = resources.fileSize {
                let formatter = ByteCountFormatter()
                formatter.allowedUnits = [.useMB, .useKB]
                formatter.countStyle = .file
                return formatter.string(fromByteCount: Int64(fileSize))
            }
        } catch {
            // 忽略错误
        }
        return ""
    }
    
    private func testPythonCommunication() {
        isProcessing = true
        processingProgress = 0.0
        processingStatus = "测试 Python 通信..."
        
        Task {
            do {
                let tempDir = FileManager.default.temporaryDirectory
                let outputPath = tempDir.appendingPathComponent("test_output.tiff")
                
                let _ = try await pythonProcessor.testPythonScript(
                    outputPath: outputPath.path
                ) { progress, status in
                    await MainActor.run {
                        processingProgress = progress
                        processingStatus = status
                    }
                }
                
                await MainActor.run {
                    if let imageData = try? Data(contentsOf: outputPath),
                       let testImage = NSImage(data: imageData) {
                        processedImage = testImage
                        processingStatus = "测试成功！"
                    } else {
                        processingStatus = "测试图像加载失败"
                    }
                    isProcessing = false
                }
                
                // 延迟清理临时文件，确保图像已加载到内存
                DispatchQueue.global().asyncAfter(deadline: .now() + 1.0) {
                    try? FileManager.default.removeItem(at: outputPath)
                }
                
            } catch {
                await MainActor.run {
                    isProcessing = false
                    processingStatus = "测试失败: \(error.localizedDescription)"
                }
            }
        }
    }
    
    // MARK: - 保存图片功能
    
    private func saveProcessedImage() {
        guard let image = processedImage else { return }
        saveImageWithDialog(image: image, defaultName: "processed_image", title: "保存处理后的图片")
    }
    
    private func saveOriginalImage() {
        guard let image = originalProcessedImage else { return }
        saveImageWithDialog(image: image, defaultName: "original_image", title: "保存原图 (TIFF)", forceFormat: .tiff)
    }
    
    private func saveImageWithDialog(
        image: NSImage, 
        defaultName: String, 
        title: String, 
        forceFormat: ImageFormat? = nil
    ) {
        
        let savePanel = NSSavePanel()
        
        if let forceFormat = forceFormat {
            // 强制格式（如原图保存为 TIFF）
            switch forceFormat {
            case .tiff:
                savePanel.allowedContentTypes = [.tiff]
                savePanel.nameFieldStringValue = "\(defaultName).tiff"
            case .jpeg:
                savePanel.allowedContentTypes = [.jpeg]
                savePanel.nameFieldStringValue = "\(defaultName).jpg"
            case .png:
                savePanel.allowedContentTypes = [.png]
                savePanel.nameFieldStringValue = "\(defaultName).png"
            }
        } else {
            // 允许用户选择格式
            savePanel.allowedContentTypes = [.jpeg, .png, .tiff]
            savePanel.nameFieldStringValue = defaultName
        }
        
        savePanel.canCreateDirectories = true
        savePanel.isExtensionHidden = false
        savePanel.allowsOtherFileTypes = false
        savePanel.title = title
        savePanel.message = "选择保存位置和格式"
        
        savePanel.begin { response in
            if response == .OK, let url = savePanel.url {
                Task {
                    await saveImageToURL(image: image, url: url, forceFormat: forceFormat)
                }
            }
        }
    }
    
    private func saveImageToURL(image: NSImage, url: URL, forceFormat: ImageFormat? = nil) async {
        await MainActor.run {
            processingStatus = "保存图片中..."
        }
        
        do {
            // 确定保存格式
            let format: ImageFormat
            if let forceFormat = forceFormat {
                format = forceFormat
            } else {
                // 根据文件扩展名确定格式
                let fileExtension = url.pathExtension.lowercased()
                switch fileExtension {
                case "jpg", "jpeg":
                    format = .jpeg
                case "png":
                    format = .png
                case "tiff", "tif":
                    format = .tiff
                default:
                    format = .jpeg // 默认格式
                }
            }
            
            var imageData: Data?
            
            guard let tiffData = image.tiffRepresentation,
                  let bitmapRep = NSBitmapImageRep(data: tiffData) else {
                await MainActor.run {
                    processingStatus = "图片格式转换失败"
                }
                return
            }
            
            switch format {
            case .jpeg:
                imageData = bitmapRep.representation(using: .jpeg, properties: [.compressionFactor: 0.9])
            case .png:
                imageData = bitmapRep.representation(using: .png, properties: [:])
            case .tiff:
                imageData = bitmapRep.representation(using: .tiff, properties: [:])
            }
            
            guard let data = imageData else {
                await MainActor.run {
                    processingStatus = "图片编码失败"
                }
                return
            }
            
            try data.write(to: url)
            
            await MainActor.run {
                processingStatus = "图片保存成功: \(url.lastPathComponent)"
            }
            
            // 3秒后恢复状态
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            await MainActor.run {
                processingStatus = "就绪"
            }
            
        } catch {
            await MainActor.run {
                processingStatus = "保存失败: \(error.localizedDescription)"
            }
            
            // 3秒后恢复状态
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            await MainActor.run {
                processingStatus = "就绪"
            }
        }
    }
}

#Preview {
    ContentView()
}