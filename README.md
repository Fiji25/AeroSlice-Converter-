# AeroSlice Converter

**0.3.4 · 实验版**　将航模 Surface 曲面重建为带厚度的网格，导出 STL 或 3MF，供桌面切片器使用。

[推荐切片设置](#推荐切片设置) · [刀路对比](docs/arachne.md) · [源码启动](#源码启动) · [曲面重建说明](docs/surface_fit_zh.md) · [English](#english)

## 推荐切片设置

**已重建的 0.45 mm 连续薄壁件，推荐在拓竹 Bambu Studio 中先试 Arachne（A 墙），墙过渡阈值角度 50°、墙最小线宽 80%。** 这组参数适合先检查单道外皮和内部筋板的衔接。在软件中选择连续薄壁后，仍需到切片器里设置墙生成器。

1. 将重建件单独放在一个盘内。已有实体薄壁的文件可直接切片，避免重复加厚。
2. 在拓竹的全局工艺中打开高级选项，进入“质量”，将“墙生成器”改为 **Arachne**。搜索下表中的参数名，按推荐值设置。
3. 在“强度”里核对墙数、顶底层和填充。检查对象级设置是否覆盖全局工艺。选好切片模式后切片，再查看“线宽”和“接缝”预览。

| Bambu Studio 参数 | 推荐起点 |
| --- | --- |
| 墙生成器 | **Arachne** |
| 墙过渡阈值角度 | **50°** |
| 墙最小线宽 | **80%** |
| 墙过渡长度 / 墙过渡过滤间距 | 100% / 25% |
| 墙分布计数 / 最小特征尺寸 | 1 / 25% |
| 切片模式 / 墙层数 | 奇偶（Even-Odd） / 1 |

以下是实测样件的配套参数。换用其他零件时，请按该件的设计要求调整顶底层、填充和切片模式。

| 样件工艺 | 实测设置 |
| --- | --- |
| 打印机 / 喷嘴 / 材料 | X2D / 0.4 mm / PLA（1.26 g/cm³） |
| 层高 / 首层 | 0.25 mm / 0.20 mm |
| 外墙 / 内墙标称线宽 | 0.42 mm / 0.45 mm |
| 顶层 / 底层 / 稀疏填充 | 0 / 3 / 0% |
| 切片间隙闭合半径 / 支撑 | 0.049 mm / 关闭 |

### 为什么推荐 Arachne

在同一份 **Elevator1 右件 0.45 mm 重建网格** 上，经典模式虽然设为一层墙，部分薄壁仍出现两条高度重叠的路径。Arachne 能在这些位置合并走线。调整过渡角度后，更多筋根处的外墙可以连续铺料。

| 墙生成器 | 过渡角度 | 墙最小线宽 | 拓竹估重 |
| --- | ---: | ---: | ---: |
| 经典 | — | — | 32.78 g |
| Arachne 基准 | 10° | 85% | 19.24 g |
| Arachne 轻量备选 | 50° | 85% | 19.36 g |
| **Arachne 推荐** | **50°** | **80%** | **19.87 g** |

![第 173 层直筋与外皮的连接处，左为 Arachne 基准，右为推荐设置](docs/images/arachne-173.png)

橙线是重建网格截面，深绿线是挤出中心线，浅绿是根据 G-code 线宽估算的铺料范围。箭头处的局部缺口在右图中已接上。

> 结果来自 Bambu Studio 02.09.01.70 实际切片，尚未试打。19.87 g 只对应此样件。其他材料、网格和打印机需要重新验证。模型自带的凸起、接缝和挤出起停仍可能留下痕迹。参见[完整对照和局限](docs/arachne.md)。

## 首次转换

1. 导入原始 STL 或 3MF，选择“连续薄壁”。开放外皮和筋板可先用自动判断。应保留体积的零件选择“保留闭合实体”。
2. 可先试目标壁厚 0.45 mm、重建精度 0.10 mm，开启“贴合原始曲面”和“精细平顺”。这两个尺寸分别控制几何厚度和重建精度，打印层高另行设置。
3. 选择输出目录，导出到新文件。对照原件检查舱口、孔位、筋板和装配面。双侧加厚会改变外形尺寸。
4. 切片后逐层查看筋板有无断线、开口有无封堵、外墙有无重复挤出。先试打小件，再决定是否批量使用。

**版本说明**　此版本的连续薄壁转换默认使用 Regular。上表的奇偶模式是针对重建样件的拓竹工艺选择。单独的“拓竹奇偶项目”属于实验功能，可能改变结构或增加接缝，本页数据不适用于该路径。

## 源码启动

建议使用 Python 3.12。源码包不含已编译程序、第三方运行库或商业航模文件。

### Windows

在解压后的项目根目录打开 PowerShell，执行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

首次安装后可双击 `run.bat`。本机构建使用 `build.bat`，生成目录为 `dist_verified/AeroSliceConverter_0.3.4/`。

### macOS

Apple Silicon 测试路径需要 macOS 14 或更新版本及原生 ARM64 Python 3.12。运行 `bash run_macos.command`，详见 [macOS 说明](docs/macos_apple_silicon.md)。

### 测试和命令行

激活虚拟环境后，在项目根目录执行以下命令。合成样件可用于熟悉操作，无需下载航模。

```sh
python main.py --help
python main.py fixtures .tmp/examples
python -m pytest -q
```

## 反馈与许可

提交问题前请阅读[参与说明](CONTRIBUTING.md)。提供版本、参数和可复现步骤，隐去个人路径，请勿上传无权公开的模型或工程。

项目统一许可及贡献者商业授权安排待定。仓库公开不代表获得任意商业使用或再分发授权。第三方依赖另有许可，尤其请在打包和分发前核对 [MeshLib 等依赖的声明](THIRD_PARTY_NOTICES.md)。

## English

AeroSlice Converter turns surface meshes into thin-wall STL or 3MF geometry. For the tested 0.45 mm reconstructed part, start with **Arachne, 50° wall transitioning threshold angle and 80% minimum wall width** in Bambu Studio. Inspect the ribs, openings and seams before printing. The 19.87 g estimate applies to one X2D slicing test only. No physical print has been verified.

Use Python 3.12, install `requirements.txt` in a virtual environment, then run `python main.py`. See [third-party notices](THIRD_PARTY_NOTICES.md) before distribution. The project-wide license is pending.
