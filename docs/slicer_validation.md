> 历史文档：下文保留旧版流程及其验证条件。0.3.0 当前默认与验证范围见 [本版说明](release_0.3.0.md) 和根目录 README。

# 实际切片验证 · 2026-10-19

已实际调用本机`D:/Software/Bambu Studio/bambu-studio.exe`。Windows版--help未回传文本；通过实际STL→3MF导出和[Bambu官方参数](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage)执行验证。帮助/导出探测未确认时仅记为官方CLI候选，实际输出才构成通过证据。

源为0mm厚、20mm宽、25mm高的开放竖直三角网格片，Regular沿中心面加厚成0.45mm、12面的封闭实体。输出：`output/acceptance/open_sheet_regular/converted.3mf`，并非预先有厚度的测试块。

采用现有完整P1S机器/工艺/耗材配置的副本：0.2mm层高、0.45mm线宽、1墙、0%填充、Arachne。源配置未改，副本保存在`output/slicer_acceptance_v4/profiles`。只生成文件，未连接打印机或启动打印。

实际生成`run/plate_1.gcode`：125个有挤出的Z高度，每层均有大于18mm的长壁路径，覆盖Z=0.2–25.0mm，已知薄片路径检查通过。证据：`path_acceptance.json`、`summary.json`、`run/slicer_report.json`、`run/result.json`与`run/invocation.json`。

**必须保留的失败：** G-code生成后Bambu返回`-13 / Failed exporting 3mf files.`，切片工程3MF未保存成功。软件记为`paths_detected_project_export_failed`，保留G-code，未把工程保存失败伪报为成功。125层路径可核验；切片工程导出问题仍需定位。首次尝试及失败探测保存在同名v1/v2/v3输出目录。

Orca已验证几何CLI导出，未完成其真实切片路径验收；Prusa未检测到可用安装，未实测。真实StartUP机翼Regular转换、翼皮/加强片逐层与Cura比较、安装槽/走线孔/舵面/尖锐尾缘的真实路径验收、物理打印与飞行均未完成。

G-code支持常见文本G0/G1与E模式；G2/G3只记录端点并警告，不解析所有宏和方言。薄片路径通过不代表所有航模或所有切片器版本均兼容。质量估算不替代实际耗材称量。
