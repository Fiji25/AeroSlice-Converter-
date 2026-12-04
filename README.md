# AeroSlice Converter

**把依赖 Cura Surface 模式的航模曲面，转换为可供实体切片器处理的 STL / 3MF。**

[下载 0.3.0](https://github.com/Fiji25/AeroSlice-Converter-/releases/tag/v0.3.0) · [更新说明](docs/release_0.3.0.md) · [问题反馈](https://github.com/Fiji25/AeroSlice-Converter-/issues) · [English](#english)

当前版本：**0.3.0 · 实验版本**。默认 **连续薄壁实体 + Regular 普通切片**，旧逐层 Even-Odd 方案仍可手动选择。当前实际刀路验证以 Bambu Studio 为主；不保证所有模型、打印机或切片器均通过。

## 下载与启动

在 [v0.3.0 发布页](https://github.com/Fiji25/AeroSlice-Converter-/releases/tag/v0.3.0) 选择文件：

| 文件 | 用途 |
| --- | --- |
| `AeroSliceConverter_0.3.0_Windows_x64.zip` | Windows 桌面程序，完整解压即可运行，无需另装 Python |
| `AeroSliceConverter_0.3.0_Source.zip` | 本版源码、测试及构建文件；不含航模或用户项目模板 |
| `AeroSliceConverter_0.3.0_SHA256SUMS.txt` | 下载文件的 SHA-256 校验值 |

Windows 用户双击 `AeroSliceConverter.exe`。请保留同目录的 `_internal` 文件夹和 `AeroSliceCLI.exe`，不要只复制一个 EXE。已有版本可以另放文件夹保存。

macOS 目前只提供 Apple Silicon 源码启动和构建支持，**没有经过本项目原生验收的 Mac 成品**，Windows ZIP 不能在 Mac 上直接运行。见 [macOS 说明](docs/macos_apple_silicon.md)。

## 0.3.0 更新了什么

- **默认连续薄壁 + Regular**：从原始曲面建立有限厚度的连续实体，不再默认叠加逐层薄片。
- **增加 Surface 外皮类型**：封闭但没有材料厚度的外皮可以显式重建为空腔薄壁；真正的闭合实体仍可保留。
- **Regular 支持原始平底处理**：对检测到闭合平底边的零件，去除重建时向原底面下方延伸的材料。
- **导出前实际切片验证**：默认用本机拓竹和用户的完整项目模板切片，检查每个预期非空层的材料边界采样。失败时不发布成品文件。
- **检查实际写出的文件**：先暂存、回读、验证，再发布同一份文件；不覆盖原始模型或已有成品。复用转换结果时，刀路验证仍会重新执行。

完整变更见 [0.3.0 发布说明](docs/release_0.3.0.md)。

## 第一次使用

1. **导入原始模型。** 支持 STL / 3MF 和文件夹导入。STL 按毫米处理，请核对尺寸；不要把旧逐层成品当成原始 Surface 再次加厚。
2. **确认结构类型。** 开放复杂曲面可从“自动判断”开始。封闭却没有厚度的外皮选“Surface 外皮”；真正的实体选“保留闭合实体”。自动判断无法替代设计意图判断。
3. **设置几何参数。** 默认壁厚 0.45 mm、曲面重建精度 0.10 mm。需要时启用“保留原始平底”。连续双侧加厚会使外轮廓名义上增加约半个壁厚，应核对孔槽、拼接面和间隙。
4. **准备拓竹模板。** 在 Bambu Studio 中选好目标打印机、工艺和耗材，将一个已能正常切片的项目另存为完整 3MF。纯几何 3MF 不含所需打印配置。
5. **配置验证。** 在软件右侧选择“拓竹程序和项目模板”，保留“导出前运行拓竹刀路验证”。模板中的模型、图片、对象覆盖设置和可变层高不会复制到验证工程。
6. **一键转换并导出。** 选择输出目录，等待明确的成功或失败提示。进度 100% 本身不代表已成功导出。
7. **查看成品设置卡。** 导出仍是纯几何 STL / 3MF。在拓竹中使用相同模板和记录的设置，并查看实际外皮、筋板、薄尾缘与首层刀路；换机型或工艺后重新验证。

明确取消验证勾选后，可以仅导出几何。此时界面会显示“未验证刀路”，不能把它当作通过切片验证的结果。桌面输出只包含模型文件，不自动附带 JSON 或最终打印 G-code；设置卡 TXT 由用户主动另存。

## 三个容易混淆的数值

| 参数 | 在哪里设置 | 决定什么 |
| --- | --- | --- |
| 几何壁厚，例如 0.45 mm | 转换器 | 重建实体的材料厚度 |
| 重建精度，例如 0.10 mm | 转换器 | 曲面近似与计算量，不是打印层高 |
| 打印层高、首层高度、挤出线宽 | 切片器 | 实际分层和挤出路径，仍受几何与墙生成器影响 |

连续薄壁不绑定打印层高，**不等于可以仅靠改变切片线宽就独立控制所有外皮和筋板的实际宽度**。已有几何厚度仍影响墙数、填充与细节保留；必要时应重新转换。

## 验证了什么，还没有验证什么

| 检查 | 0.3.0 记录 |
| --- | --- |
| 源码回归 | 131 项测试通过；源码 ZIP 解压后也通过同一套测试 |
| 打包程序 | Windows GUI / CLI 均完成转换、实际切片、验证与导出流程 |
| 合成带筋机翼 | P1S 0.4、Regular、0.20 mm 层高；160 层、415214 个边界采样点，零未覆盖 |
| StartUP 机翼 2 | 几何检查通过；指定模板下边界覆盖约 99.4%，端部仍有局部未覆盖点，严格验证会拦截 |
| X2D / P2S | 尚未独立验收；需要各自完整模板重新验证 |
| PrusaSlicer / OrcaSlicer | 属于模型兼容目标，完整流程尚未独立验收 |
| 实物打印、强度与飞行 | 未由上述软件检查证明 |

本版实际切片记录使用 **Bambu Studio 02.09.01.70**。验证采用 Arachne、所选 Regular / Even-Odd、固定模板层高、零 XY / 象脚补偿、无底筏、关闭圆弧拟合；温度、流量和速度来自用户模板，不提供适用于所有耗材的通用温度或发泡流量。

边界采样间隔不超过 0.20 mm，按每段线宽半径另加 0.10 mm 几何容差判断覆盖；切平面取下侧 0.00001 mm 极限，避免共面端盖歧义。回抽偿还、支撑、裙边和启动排料不算模型覆盖证据。遇到未覆盖点、未知路径类型、无法解释的喷头编号或超出完整验证预算时，不会自动判定通过。当前不做多材料映射。

**边界采样不是连续材料体积覆盖证明，也不是原版 Cura 刀路等价或实物打印证明。** 小于采样尺度的细节、局部填充、孔槽尺寸、层间结合、拉丝和气泡仍需检查。较小的重建精度数值通常需要更多内存和时间，不保证一定成功。

## 旧逐层 Even-Odd 方案

只在手动选择“逐层重建”时使用。切片层高和首层高度都须匹配重建层高，使用 Even-Odd、Arachne，保持原 Z 方向和层高基准，关闭自适应层高。逐层成品可能有台阶和相邻层接触面；不要整栈自动修复、布尔合并或再次加厚。需要更改重建层高时，重新导入原始模型。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 提示需要完整模板 | 在拓竹中另存包含打印机、工艺与耗材的原生 3MF 项目，不能用纯几何模型代替 |
| 开放曲面无法保留为实体 | 恢复自动重建或指定正确曲面角色；不能靠“保留实体”跳过实体化 |
| 原本应为空腔却变成实心 | 检查是否将封闭零厚度外皮当成了普通闭合实体，改选 Surface 外皮并重新转换 |
| 几何通过，但刀路检查失败 | 保留首条错误、层号和模板条件，查看缺失部位；不要仅为了导出就把失败当成通过 |
| 连续薄壁仍有三角纹理 | 输出仍是近似三角网格，不是无损 CAD 曲面；旧逐层成品也不会因改参数而自动变光滑 |
| 实物拉丝、孔洞或气泡 | 软件不能单凭几何诊断打印温度、流量、回抽、耗材含水率或机械状态 |

## 从源码运行

Windows 推荐 **Python 3.12 x64**：

```powershell
git clone https://github.com/Fiji25/AeroSlice-Converter-.git
cd AeroSlice-Converter-
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

运行测试与 Windows 构建：

```powershell
New-Item -ItemType Directory -Force .tmp
.venv\Scripts\python.exe -m pytest -q --basetemp .tmp/pytest-local
.\build.bat
```

Windows 构建输出位于 `dist_verified/AeroSliceConverter_0.3.0/`。macOS 原生构建入口为 `tools/build_macos.py`，依赖与平台限制见 [macOS 文档](docs/macos_apple_silicon.md)。

命令行示例：

```text
AeroSliceCLI convert input.stl --output out --verify-template printer.3mf --slicer-exe "C:/path/to/bambu-studio.exe"
AeroSliceCLI convert input.stl --output out --geometry-only
AeroSliceCLI convert input.stl --output out --reconstruction layered --mode even-odd --geometry-only
```

验证与 `--geometry-only` 必须明确选择其一。批量使用 `batch` 子命令；手工角色及混合结构宜先逐件确认。

## 反馈与许可

提交问题时请附软件版本、原始或已转换模型、重建方式、壁厚 / 精度、切片器与机型、层高 / 首层高度、首条错误和问题层截图。只分享有权公开的最小复现，**不要上传付费航模或私人打印项目**。

本项目为实验性的源码可见项目，**项目统一许可及贡献者商业授权安排仍待确定**，不能因仓库公开就视为获得任意商业或再分发授权。MeshLib 等依赖适用各自许可，当前依赖具有非商业及第三方转移限制；使用、构建或分发前请阅读 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。本版没有扩大这些授权。

赞助是自愿支持，不是购买软件或获得售卖权。作者计划结合贡献质量、影响及维护投入，讨论从实际收到的赞助中回馈贡献者；不承诺固定金额、比例或时间。参与改进见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## English

AeroSlice Converter reconstructs zero-thickness RC-aircraft skins and ribs originally intended for Cura Surface mode into STL / geometry 3MF for solid slicing. **0.3.0 defaults to continuous thin-wall reconstruction and Regular slicing.** Legacy layered Even-Odd reconstruction remains an explicit option.

Download the complete Windows x64 archive from [v0.3.0 Releases](https://github.com/Fiji25/AeroSlice-Converter-/releases/tag/v0.3.0), extract it, and launch `AeroSliceConverter.exe`. Keep `_internal` beside the executables. Source/build support is provided for Apple Silicon; native macOS execution has not been accepted.

Import the original model. Explicitly mark closed zero-thickness skins as **Surface 外皮**; preserve genuine closed solids. Geometry thickness and reconstruction accuracy are separate from printing layer height and extrusion width. Continuous reconstruction thickens both sides and may shift the exterior by approximately half the chosen thickness.

Export-time Bambu verification is enabled by default. Select the local slicer executable and a complete native Bambu project containing the intended printer, process and filament settings. The test replaces the template geometry, discards object overrides and variable-layer settings, and checks the serialized output before publishing it. Export remains geometry-only: use the same template and recorded settings when importing it into Bambu. Revalidate after changing printers or processes. Explicit **geometry-only** export is available and is labelled unverified.

131 source tests passed. Both packaged Windows entry points completed the GUI conversion, actual slicing, coverage check and export flow. A synthetic ribbed wing passed 160 layers and 415214 boundary samples on a particular P1S setup. **StartUP wing 2 still has local end-contour omissions and is rejected by the strict check. X2D/P2S and complete PrusaSlicer/OrcaSlicer workflows have not been independently accepted.**

Coverage checks sample every expected nonempty layer at intervals no greater than 0.20 mm, with extrusion half-width plus 0.10 mm tolerance. Purge, adhesion and support paths do not count. This is not a continuous-volume, Cura-path-equivalence, physical-print, strength or flight-readiness proof. Small details, local fill and dimensional changes still require inspection. See the [release notes](docs/release_0.3.0.md) for conditions and limitations.

The project-wide license and contributor commercial arrangements remain pending. Source availability is not a blanket commercial or redistribution grant. Dependencies have separate terms, including MeshLib restrictions; consult [third-party notices](THIRD_PARTY_NOTICES.md) before use or distribution.
