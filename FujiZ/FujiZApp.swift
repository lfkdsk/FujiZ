import SwiftUI

@main
struct FujiZApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
        .windowStyle(.titleBar)
        .windowToolbarStyle(.unified)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("打开 RAF 文件...") {
                    // TODO: 实现文件打开
                }
                .keyboardShortcut("o")
            }
        }
    }
}