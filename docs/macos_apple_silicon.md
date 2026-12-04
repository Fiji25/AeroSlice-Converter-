# Apple Silicon macOS support / M 系列 Mac 支持

## English

**Version stays 0.2.5. Status: source launch and native build support added; no Mac execution or .app build has been verified from the Windows development host.** An Apple Silicon build must be produced on macOS. Existing Windows ZIPs are not Mac applications.

Target: Apple Silicon (M-series), native ARM64 Python 3.12, macOS 14 or newer. Intel Macs and Rosetta Python are excluded from this build target. All 12 pinned runtime distributions have compatible macOS ARM64/universal2 or pure-Python wheels listed on PyPI; transitive dependency installation and actual native operation still need the macOS build run.

### Run from source on a Mac

1. Install Python 3.12 for macOS from [python.org](https://www.python.org/downloads/macos/). Use its native ARM64 / universal2 build.
2. Extract the complete source archive into a writable folder. Double-click `run_macos.command`, or run `bash run_macos.command` from Terminal in that folder.
3. The first launch creates `.venv-macos-arm64` beside the source and downloads the pinned runtime dependencies. Keep the whole folder together. Later launches reuse that environment. The launcher verifies native architecture and does not modify system Python or use sudo.
4. Import the original STL / 3MF from the application's buttons. Default reconstruction remains layered. Optional continuous thin-wall mode leaves printing layer and first-layer heights to the slicer. The known geometric and toolpath limitations in the README still apply.

This is a Python source launcher, **not** a prebuilt .app. A first-launch failure should include the Terminal error when reported; it is not proof of a model-conversion failure.

### Build the standalone .app on Apple Silicon

From a native Python 3.12 virtual environment in the source folder:

```bash
python3.12 -m venv .venv-macos-arm64
source .venv-macos-arm64/bin/activate
python tools/build_macos.py
```

The build checks the host, installs dependencies, runs the source tests with an offscreen Qt platform, runs real layered/continuous CLI conversion on synthetic geometry, builds an ARM64 `.app`, verifies its main executable and CLI architectures plus the ad-hoc signature, and runs conversion again through the bundled CLI. It then uses `ditto` to create the archive while preserving application symlinks and executable permissions.

Expected output **after a successful Mac build**:

- `dist_macos/AeroSlice Converter.app`
- `dist_macos/AeroSliceConverter_0.2.5_macOS_arm64.zip`
- `dist_macos/build_report.json`, SHA-256 and resolved dependency list

The `.app` contains its runtime; end users do not need Python installed. It is a test build without Developer ID signing or Apple notarization. Local ad-hoc signing is not Apple distribution approval. Follow [Apple's guidance](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unknown-developer-mh40616/mac) only for an app whose origin you trust; do not disable system-wide security.

### Build using GitHub Actions

Upload the updated source files, **including the hidden `.github` directory**, to your repository. Open **Actions → Build macOS Apple Silicon test app → Run workflow**. The workflow uses the `macos-14` ARM64 runner with Python 3.12 and checks the actual architecture before building. It runs only when manually requested, needs no release-write permissions, and does not publish a GitHub Release.

After success, download the `AeroSlice-macOS-arm64-test-build` artifact. Extract the outer Actions artifact first, then the inner `AeroSliceConverter_0.2.5_macOS_arm64.zip`. Check `build_report.json` for the actual result. An available workflow file is not a completed build.

### What remains to verify on a real Mac

The automated source/CLI checks do not certify the Cocoa/OpenGL preview, trackpad behavior, Finder launch, clipboard, or actual Bambu/Orca slicing on macOS. Check these on the extracted .app: open it from Finder, import a model whose name contains spaces/Chinese, rotate/zoom its preview, convert and export, verify no automatic JSON beside the model, and repeat export to check cache reuse. Try both reconstruction methods. Keep a screenshot and the build report with any issue.

The slicer picker accepts `.app` bundles on macOS and reads the real executable from `Contents/Info.plist`; CLI capability and success are checked separately. No installed slicer, configuration or printer is guessed. Conversion itself is offline after dependency installation.

### Licensing

See [third-party notices](../THIRD_PARTY_NOTICES.md). The existing MeshLib transfer/non-commercial restrictions and pending project license are unchanged. Build support does not grant permission to redistribute dependencies. Do not interpret a successful test build as resolved distribution authorization.

## 中文

**版本仍为 0.2.5。当前已补充源码启动与原生打包流程；本次开发环境是 Windows，尚未在 Mac 上运行或生成经过验证的 .app。** Windows 软件包不能直接在 Mac 上使用。

目标为 M 系列 Mac、原生 ARM64 Python 3.12、macOS 14 或更新版本；本构建不面向 Intel 或 Rosetta Python。已核对 12 项固定运行依赖在 PyPI 上均有兼容 wheel，但完整依赖安装、运行和原生构建仍需 Mac 执行。

### Mac 用户从源码启动

1. 从 [python.org](https://www.python.org/downloads/macos/) 安装 macOS 版 Python 3.12，使用原生 ARM64 / universal2。
2. 完整解压源码包到可写文件夹，双击 `run_macos.command`；也可在此文件夹的终端运行 `bash run_macos.command`。
3. 首次启动会联网安装依赖到同目录 `.venv-macos-arm64`，以后复用。无需 sudo，不改系统 Python，不要拆散文件夹。
4. 用软件内的导入按钮读取原始 STL / 3MF。默认仍为逐层；连续薄壁可选，打印层高与首层由切片器选择。原有几何及刀路限制仍适用。

这是需要 Python 的源码启动方案，**不是已经生成的 .app**。首次失败请保留终端报错，不要把依赖安装问题误认为模型问题。

### 制作无需 Python 的 Mac 软件包

在原生 M 系列 Mac 上执行上方构建命令。脚本会检查架构、安装依赖、运行源码测试、实测两种 CLI 转换、构建 ARM64 `.app`，再检查架构、本地签名和打包后 CLI 转换。成功后才会生成 `dist_macos/AeroSliceConverter_0.2.5_macOS_arm64.zip`。成品内置运行环境，用户无需另装 Python。

也可将完整更新后的源码上传 GitHub，注意包含隐藏的 `.github` 文件夹，然后进入 **Actions → Build macOS Apple Silicon test app → Run workflow**。流程仅手动触发，不会自动发布 Release。成功后下载名为 `AeroSlice-macOS-arm64-test-build` 的构建产物，先解压外层，再解压其中的 Mac 软件 ZIP。以 `build_report.json` 为实际结果，不能把“已有脚本”当成“已经构建通过”。

测试包尚无 Developer ID 签名和 Apple 公证，本地临时签名不等于通过 Apple 分发审核。仅对确认来源可信的应用按 [Apple 官方说明](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unknown-developer-mh40616/mac)处理提示，不关闭系统全局安全保护。

### 仍需真实 Mac 验证

Finder 启动、Cocoa/OpenGL 预览、触控板旋转缩放、剪贴板、中文/空格路径、实际导入导出与缓存，以及 macOS 上的拓竹/Orca 切片仍待检查。源码/CLI 测试不代表这些项目通过。切片器选择支持 `.app`，按真实 Info.plist 寻找程序，不猜测安装位置或打印配置。依赖首次安装之后，转换离线进行。

MeshLib 再分发限制和项目正式许可仍未解决，详见[第三方声明](../THIRD_PARTY_NOTICES.md)。本次只补充构建支持，不新增第三方分发授权。
