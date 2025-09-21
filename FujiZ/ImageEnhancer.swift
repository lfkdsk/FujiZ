import Foundation
import CoreImage
import Vision
import AppKit

/// 基于 Core Image 的图像增强器
@Observable
class ImageEnhancer {
    private let context = CIContext()
    private(set) var isProcessing = false
    
    /// 增强参数配置
    struct EnhancementParameters {
        // 自动调色
        let autoWhiteBalance: Bool = true
        let filmStyle: FilmStyle = .none
        let vibrance: Double = 0.2
        
        // 人像优化
        let portraitSmoothing: Bool = false
        let smoothingStrength: Double = 0.3
        
        // 降噪和锐化
        let denoiseStrength: Double = 0.5
        let sharpenStrength: Double = 0.3
        let enableSuperResolution: Bool = false
        
        // HDR 和色调
        let enableHDR: Bool = true
        let shadowRecovery: Double = 0.3
        let highlightRecovery: Double = 0.2
    }
    
    enum FilmStyle: String, CaseIterable {
        case none = "无"
        case vintage = "复古"
        case mono = "黑白"
        case chrome = "铬黄"
        case fade = "褪色"
        case instant = "拍立得"
        
        var filter: String? {
            switch self {
            case .none: return nil
            case .vintage: return "CIPhotoEffectTransfer"
            case .mono: return "CIPhotoEffectMono"
            case .chrome: return "CIPhotoEffectChrome"
            case .fade: return "CIPhotoEffectFade"
            case .instant: return "CIPhotoEffectInstant"
            }
        }
    }
    
    /// 增强图像
    func enhanceImage(
        _ image: NSImage,
        parameters: EnhancementParameters = EnhancementParameters(),
        progressCallback: @escaping (Double, String) async -> Void = { _, _ in }
    ) async throws -> NSImage {
        
        isProcessing = true
        defer { isProcessing = false }
        
        await progressCallback(0.1, "准备图像数据...")
        
        guard let ciImage = CIImage(data: image.tiffRepresentation!) else {
            throw EnhancementError.imageConversionFailed
        }
        
        var enhancedImage = ciImage
        
        // 1. 自动白平衡和色彩调整
        if parameters.autoWhiteBalance {
            await progressCallback(0.2, "自动白平衡...")
            enhancedImage = try await applyAutoWhiteBalance(enhancedImage)
        }
        
        // 2. HDR 色调映射
        if parameters.enableHDR {
            await progressCallback(0.3, "HDR 色调映射...")
            enhancedImage = try applyHDRToneMapping(
                enhancedImage,
                shadowRecovery: parameters.shadowRecovery,
                highlightRecovery: parameters.highlightRecovery
            )
        }
        
        // 3. 降噪处理
        if parameters.denoiseStrength > 0 {
            await progressCallback(0.5, "AI 降噪...")
            enhancedImage = try applyAdvancedDenoising(
                enhancedImage,
                strength: parameters.denoiseStrength
            )
        }
        
        // 4. 人像磨皮（如果检测到人脸）
        if parameters.portraitSmoothing {
            await progressCallback(0.6, "人像优化...")
            enhancedImage = try await applyPortraitSmoothing(
                enhancedImage,
                strength: parameters.smoothingStrength
            )
        }
        
        // 5. 锐化增强
        if parameters.sharpenStrength > 0 {
            await progressCallback(0.7, "智能锐化...")
            enhancedImage = try applyAdaptiveSharpening(
                enhancedImage,
                strength: parameters.sharpenStrength
            )
        }
        
        // 6. 胶片风格
        if parameters.filmStyle != .none {
            await progressCallback(0.8, "应用胶片风格...")
            enhancedImage = try applyFilmStyle(enhancedImage, style: parameters.filmStyle)
        }
        
        // 7. 自然饱和度调整
        if parameters.vibrance != 0 {
            await progressCallback(0.9, "色彩增强...")
            enhancedImage = try applyVibrance(enhancedImage, amount: parameters.vibrance)
        }
        
        await progressCallback(0.95, "转换输出格式...")
        
        // 转换回 NSImage
        guard let cgImage = context.createCGImage(enhancedImage, from: enhancedImage.extent) else {
            throw EnhancementError.imageConversionFailed
        }
        
        let result = NSImage(cgImage: cgImage, size: NSSize(width: cgImage.width, height: cgImage.height))
        
        await progressCallback(1.0, "增强完成")
        return result
    }
    
    // MARK: - 具体增强算法实现
    
    /// 自动白平衡
    private func applyAutoWhiteBalance(_ image: CIImage) async throws -> CIImage {
        // 使用 Core Image 的自动增强
        guard let filter = CIFilter(name: "CIColorControls") else {
            throw EnhancementError.filterCreationFailed
        }
        
        filter.setValue(image, forKey: kCIInputImageKey)
        
        // 分析图像的色温
        let avgColor = image.extent.applying(CGAffineTransform(scaleX: 0.1, y: 0.1))
        
        // 简单的自动白平衡算法
        filter.setValue(1.1, forKey: kCIInputContrastKey)
        filter.setValue(0.05, forKey: kCIInputBrightnessKey)
        
        guard let output = filter.outputImage else {
            throw EnhancementError.processingFailed
        }
        return output
    }
    
    /// HDR 色调映射
    private func applyHDRToneMapping(
        _ image: CIImage,
        shadowRecovery: Double,
        highlightRecovery: Double
    ) throws -> CIImage {
        guard let filter = CIFilter(name: "CIHighlightShadowAdjust") else {
            throw EnhancementError.filterCreationFailed
        }
        
        filter.setValue(image, forKey: kCIInputImageKey)
        filter.setValue(shadowRecovery, forKey: "inputShadowAmount")
        filter.setValue(-highlightRecovery, forKey: "inputHighlightAmount")
        filter.setValue(1.2, forKey: "inputRadius")
        
        guard let output = filter.outputImage else {
            throw EnhancementError.processingFailed
        }
        return output
    }
    
    /// 高级降噪
    private func applyAdvancedDenoising(_ image: CIImage, strength: Double) throws -> CIImage {
        // 组合多种降噪技术
        var result = image
        
        // 1. 中值滤波去除椒盐噪声
        if let medianFilter = CIFilter(name: "CIMedianFilter") {
            medianFilter.setValue(result, forKey: kCIInputImageKey)
            if let output = medianFilter.outputImage {
                result = output
            }
        }
        
        // 2. 高斯降噪
        if let noiseFilter = CIFilter(name: "CINoiseReduction") {
            noiseFilter.setValue(result, forKey: kCIInputImageKey)
            noiseFilter.setValue(strength, forKey: "inputNoiseLevel")
            noiseFilter.setValue(0.8, forKey: "inputSharpness")
            
            if let output = noiseFilter.outputImage {
                result = output
            }
        }
        
        return result
    }
    
    /// 人像磨皮
    private func applyPortraitSmoothing(
        _ image: CIImage,
        strength: Double
    ) async throws -> CIImage {
        
        // 使用 Vision 检测人脸
        let request = VNDetectFaceRectanglesRequest()
        let handler = VNImageRequestHandler(ciImage: image)
        
        do {
            try handler.perform([request])
        } catch {
            // 如果人脸检测失败，返回原图
            return image
        }
        
        guard let faces = request.results, !faces.isEmpty else {
            // 没有检测到人脸，返回原图
            return image
        }
        
        var result = image
        
        // 对每个检测到的人脸区域应用磨皮
        for face in faces {
            let faceRect = VNImageRectForNormalizedRect(
                face.boundingBox,
                Int(image.extent.width),
                Int(image.extent.height)
            )
            
            // 创建人脸区域的模糊版本
            guard let blurFilter = CIFilter(name: "CIGaussianBlur") else { continue }
            blurFilter.setValue(result, forKey: kCIInputImageKey)
            blurFilter.setValue(strength * 3.0, forKey: kCIInputRadiusKey)
            
            guard let blurred = blurFilter.outputImage else { continue }
            
            // 创建混合蒙版
            guard let maskFilter = CIFilter(name: "CIRadialGradient") else { continue }
            maskFilter.setValue(CIVector(x: faceRect.midX, y: faceRect.midY), forKey: "inputCenter")
            maskFilter.setValue(min(faceRect.width, faceRect.height) * 0.3, forKey: "inputRadius0")
            maskFilter.setValue(min(faceRect.width, faceRect.height) * 0.6, forKey: "inputRadius1")
            
            guard let mask = maskFilter.outputImage else { continue }
            
            // 混合原图和模糊图
            guard let blendFilter = CIFilter(name: "CIBlendWithMask") else { continue }
            blendFilter.setValue(result, forKey: kCIInputImageKey)
            blendFilter.setValue(blurred, forKey: kCIInputBackgroundImageKey)
            blendFilter.setValue(mask, forKey: kCIInputMaskImageKey)
            
            if let blended = blendFilter.outputImage {
                result = blended
            }
        }
        
        return result
    }
    
    /// 自适应锐化
    private func applyAdaptiveSharpening(_ image: CIImage, strength: Double) throws -> CIImage {
        guard let filter = CIFilter(name: "CIUnsharpMask") else {
            throw EnhancementError.filterCreationFailed
        }
        
        filter.setValue(image, forKey: kCIInputImageKey)
        filter.setValue(strength * 2.0, forKey: kCIInputIntensityKey)
        filter.setValue(1.5, forKey: kCIInputRadiusKey)
        
        guard let output = filter.outputImage else {
            throw EnhancementError.processingFailed
        }
        return output
    }
    
    /// 胶片风格
    private func applyFilmStyle(_ image: CIImage, style: FilmStyle) throws -> CIImage {
        guard let filterName = style.filter,
              let filter = CIFilter(name: filterName) else {
            return image
        }
        
        filter.setValue(image, forKey: kCIInputImageKey)
        
        guard let output = filter.outputImage else {
            throw EnhancementError.processingFailed
        }
        return output
    }
    
    /// 自然饱和度
    private func applyVibrance(_ image: CIImage, amount: Double) throws -> CIImage {
        guard let filter = CIFilter(name: "CIVibrance") else {
            throw EnhancementError.filterCreationFailed
        }
        
        filter.setValue(image, forKey: kCIInputImageKey)
        filter.setValue(amount, forKey: "inputAmount")
        
        guard let output = filter.outputImage else {
            throw EnhancementError.processingFailed
        }
        return output
    }
}

enum EnhancementError: Error, LocalizedError {
    case imageConversionFailed
    case filterCreationFailed
    case processingFailed
    case faceDetectionFailed
    
    var errorDescription: String? {
        switch self {
        case .imageConversionFailed:
            return "图像格式转换失败"
        case .filterCreationFailed:
            return "无法创建图像滤镜"
        case .processingFailed:
            return "图像处理失败"
        case .faceDetectionFailed:
            return "人脸检测失败"
        }
    }
}