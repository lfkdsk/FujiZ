import Foundation
import AppKit

/// 处理参数结构
struct ProcessingParameters {
    let algorithm: String
    let enableDenoising: Bool
    let enableSharpening: Bool
    let denoisingStrength: Double
    let sharpeningStrength: Double
}

/// Python RAW 处理器
/// 负责与 Python 后端通信，执行图像处理任务
@Observable
class PythonRAWProcessor {
    
    // MARK: - 公共属性
    
    /// Python 版本信息
    private(set) var pythonVersion = "未知"
    
    /// Python 环境是否就绪
    private(set) var isReady = false
    
    /// Python 脚本路径
    private var pythonScriptPath: String
    
    // MARK: - 初始化
    
    init() {
        // 使用项目的绝对路径
        pythonScriptPath = "/Users/lfkdsk/Documents/Code/FujiZ/python_backend"
        
        // 如果是应用包，尝试使用包内路径
        if let bundlePath = Bundle.main.resourcePath {
            let bundlePythonPath = "\(bundlePath)/python_backend"
            if FileManager.default.fileExists(atPath: bundlePythonPath) {
                pythonScriptPath = bundlePythonPath
            }
        }
    }
    
    // MARK: - 公共方法
    
    /// 初始化 Python 环境
    func initialize() {
        Task {
            await checkPythonEnvironment()
        }
    }
    
    /// 处理 RAF 文件
    /// - Parameters:
    ///   - url: RAF 文件路径
    ///   - parameters: 处理参数
    ///   - progressCallback: 进度回调
    /// - Returns: 处理后的图像
    func processRAFFile(
        url: URL,
        parameters: ProcessingParameters,
        progressCallback: @escaping (Double, String) async -> Void = { _, _ in }
    ) async throws -> NSImage {
        
        guard isReady else {
            throw ProcessingError.pythonNotReady
        }
        
        // 创建临时输出文件
        let tempDir = FileManager.default.temporaryDirectory
        let outputPath = tempDir.appendingPathComponent("processed_\(UUID().uuidString).tiff")
        
        // 构建 Python 命令
        let command = buildPythonCommand(
            inputPath: url.path,
            outputPath: outputPath.path,
            parameters: parameters
        )
        
        await progressCallback(0.1, "启动 Python 处理器...")
        
        // 执行 Python 脚本
        let _ = try await runPythonScript(command: command) { progress, status in
            await progressCallback(progress, status)
        }
        
        await progressCallback(0.9, "加载处理结果...")
        
        // 加载处理后的图像
        guard FileManager.default.fileExists(atPath: outputPath.path) else {
            throw ProcessingError.outputFileNotFound
        }
        
        // 将图像数据加载到内存中，避免依赖临时文件
        guard let imageData = try? Data(contentsOf: outputPath),
              let image = NSImage(data: imageData) else {
            throw ProcessingError.imageLoadFailed
        }
        
        // 延迟清理临时文件
        DispatchQueue.global().asyncAfter(deadline: .now() + 1.0) {
            try? FileManager.default.removeItem(at: outputPath)
        }
        
        await progressCallback(1.0, "完成")
        return image
    }
    
    /// 测试 Python 脚本通信
    func testPythonScript(
        outputPath: String,
        progressCallback: @escaping (Double, String) async -> Void = { _, _ in }
    ) async throws -> String {
        
        guard isReady else {
            throw ProcessingError.pythonNotReady
        }
        
        // 构建测试命令
        let pythonPath = "\(pythonScriptPath)/venv/bin/python"
        let command = [
            pythonPath,
            "\(pythonScriptPath)/test_processor.py",
            outputPath,
            "test"
        ]
        
        await progressCallback(0.1, "启动 Python 测试...")
        
        // 执行测试脚本
        let result = try await runPythonScript(command: command) { progress, status in
            await progressCallback(progress, status)
        }
        
        return result
    }
    
    // MARK: - 私有方法
    
    /// 检查 Python 环境
    private func checkPythonEnvironment() async {
        do {
            // 直接使用虚拟环境中的 Python
            let pythonPath = "\(pythonScriptPath)/venv/bin/python"
            
            // 调试信息
            print("检查 Python 路径: \(pythonPath)")
            print("Python 脚本路径: \(pythonScriptPath)")
            print("文件是否存在: \(FileManager.default.fileExists(atPath: pythonPath))")
            
            let process = Process()
            process.executableURL = URL(fileURLWithPath: pythonPath)
            process.arguments = ["--version"]
            
            let pipe = Pipe()
            process.standardOutput = pipe
            process.standardError = pipe
            
            try process.run()
            process.waitUntilExit()
            
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let errorData = pipe.fileHandleForReading.readDataToEndOfFile()
            
            if let output = String(data: data, encoding: .utf8) {
                print("Python 版本输出: \(output)")
                print("进程退出状态: \(process.terminationStatus)")
                
                await MainActor.run {
                    self.pythonVersion = output.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.isReady = process.terminationStatus == 0
                }
            } else {
                print("无法读取 Python 版本输出")
                await MainActor.run {
                    self.isReady = false
                    self.pythonVersion = "输出读取失败"
                }
            }
        } catch {
            print("Python 环境检测错误: \(error)")
            await MainActor.run {
                self.isReady = false
                self.pythonVersion = "检测失败: \(error.localizedDescription)"
            }
        }
    }
    
    /// 构建 Python 命令
    private func buildPythonCommand(
        inputPath: String,
        outputPath: String,
        parameters: ProcessingParameters
    ) -> [String] {
        // 使用虚拟环境中的 Python
        let pythonPath = "\(pythonScriptPath)/venv/bin/python"
        
        var command = [
            pythonPath,
            "\(pythonScriptPath)/raf_processor.py",
            "--input", inputPath,
            "--output", outputPath,
            "--algorithm", parameters.algorithm
        ]
        
        if parameters.enableDenoising {
            command.append(contentsOf: ["--denoise", String(parameters.denoisingStrength)])
        }
        
        if parameters.enableSharpening {
            command.append(contentsOf: ["--sharpen", String(parameters.sharpeningStrength)])
        }
        
        return command
    }
    
    /// 运行 Python 脚本
    private func runPythonScript(
        command: [String],
        progressCallback: @escaping (Double, String) async -> Void
    ) async throws -> String {
        
        return try await withCheckedThrowingContinuation { continuation in
            let process = Process()
            // 直接使用 Python 可执行文件路径
            process.executableURL = URL(fileURLWithPath: command[0])
            process.arguments = Array(command.dropFirst()) // 移除 python 路径，保留脚本和参数
            
            let outputPipe = Pipe()
            let errorPipe = Pipe()
            process.standardOutput = outputPipe
            process.standardError = errorPipe
            
            // 监控输出以获取进度信息
            outputPipe.fileHandleForReading.readabilityHandler = { handle in
                let data = handle.availableData
                if !data.isEmpty, let output = String(data: data, encoding: .utf8) {
                    // 解析进度信息
                    Task {
                        await self.parseProgressOutput(output, progressCallback: progressCallback)
                    }
                }
            }
            
            process.terminationHandler = { process in
                let errorData = errorPipe.fileHandleForReading.readDataToEndOfFile()
                
                if process.terminationStatus == 0 {
                    continuation.resume(returning: "Success")
                } else {
                    let errorMessage = String(data: errorData, encoding: .utf8) ?? "Unknown error"
                    continuation.resume(throwing: ProcessingError.pythonScriptFailed(errorMessage))
                }
            }
            
            do {
                try process.run()
            } catch {
                continuation.resume(throwing: ProcessingError.pythonLaunchFailed(error))
            }
        }
    }
    
    /// 解析 Python 输出中的进度信息
    private func parseProgressOutput(
        _ output: String,
        progressCallback: @escaping (Double, String) async -> Void
    ) async {
        let lines = output.components(separatedBy: .newlines)
        
        for line in lines {
            if line.hasPrefix("PROGRESS:") {
                let parts = line.components(separatedBy: ":")
                if parts.count >= 3,
                   let progress = Double(parts[1]),
                   !parts[2].isEmpty {
                    await progressCallback(progress / 100.0, parts[2])
                }
            }
        }
    }
}

/// 处理错误类型
enum ProcessingError: Error, LocalizedError {
    case pythonNotReady
    case outputFileNotFound
    case imageLoadFailed
    case pythonScriptFailed(String)
    case pythonLaunchFailed(Error)
    
    var errorDescription: String? {
        switch self {
        case .pythonNotReady:
            return "Python 环境未就绪"
        case .outputFileNotFound:
            return "处理输出文件未找到"
        case .imageLoadFailed:
            return "无法加载处理后的图像"
        case .pythonScriptFailed(let message):
            return "Python 处理失败: \(message)"
        case .pythonLaunchFailed(let error):
            return "无法启动 Python: \(error.localizedDescription)"
        }
    }
}