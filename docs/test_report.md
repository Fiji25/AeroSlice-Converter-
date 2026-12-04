# 测试与验收报告 · 2026-10-19

**结论：可运行的0.1.0 MVP，未达到完整V1验收。** 已实现并运行真实薄壁转换、文件读写、GUI、批量、比较和切片验证；现有真实StartUP机翼未安全转换成功，不能宣称任意Cura Surface模型均已兼容。

环境：Windows 11 / 10.0.26200 / x64，Python 3.12.14。锁定依赖见requirements-lock.txt。Windows 10、其他显卡和其他电脑未实测。

## 自动化验证

38项pytest全部通过，最近记录10.31秒。证据：`output/pytest.xml`、`test_run.log`。覆盖ASCII/Binary STL、3MF多对象/实例/旋转/嵌套变换/英寸单位/production路径、恶意ZIP与XML、未知必需扩展、源文件保护、拓扑及原始非流形计数、六种壁厚、孔保持、开放外壳、交叉加强片、反转偏移、独立对象不粘连、keep几何不变、取消、批量错误隔离、Even-Odd限制、G-code模式及切片工程导出失败的区分。

测试由程序生成有限尾缘NACA0018翼型、开放外壳、零厚度内部片、交叉片、贯通孔、重叠网格、非流形网格和多对象3MF，**不是仅用立方体测试**。极尖尾缘的可靠偏置不在通过范围。

`output/acceptance`包含逐项JSON与可回读输出：

| 案例 | 结果 |
|---|---|
| NACA外皮 + 两张加强片 + 交叉内部片，Regular 0.45mm | geometry_passed，开放边0，1个物理实体，内部片采样无未覆盖分量 |
| 无端盖的开放翼型外皮 | geometry_passed；原外部顶点保留、边界形成侧壁 |
| 带贯通孔的环形曲面 | geometry_passed；孔中心不在实体内 |
| 零厚度竖直片 | geometry_passed；实际切片路径另有证据 |
| 闭合翼型，Even-Odd | 抽样截面适用；需目标切片器启用奇偶规则 |
| 含开放交叉片的机翼，Even-Odd | needs_review，不宣称开放片可直接保留 |

合成交叉机翼输出体积3971.2021508mm³，默认密度1.24g/cm³估算4.92429g；外表面顶点/面心采样最大偏差约3.06e-11mm，原网格hash不变。该误差是抽样结果，质量不是实际切片耗材。

## GUI与打包验证

源码GUI已实际检查STL读取、OpenGL显示、参数修改、后台转换、结果导出回读、错误恢复和取消恢复；证据：`output/gui_smoke/checks.json`及PNG。

独立EXE CLI已完成转换并回读3MF。打包GUI自检已通过NACA交叉片转换、后台spawn、OpenGL帧和保存，证据：`output/frozen_gui_selftest`。最终构建另复核到`output/final_package_selftest`。Qt事件循环在处理时持续计时。初次打包遗漏NumPy f2py已修复并重新验证。

目录分发包含AeroSliceConverter.exe、AeroSliceCLI.exe和_internal；未签名。最终文件及ZIP的校验见delivery_manifest.json。源码和Windows包分别提供，不包含商业航模源网格。

## 真实模型：诊断完成，转换未通过

本地已有`StartUP_Bambu_v3_X2D_0p4/X2D/01_Surface_EO020/wing_4_EO020.3mf`：417024面，原始开放边0、非流形边2902、重复面832、退化面4、法线冲突2。沿非流形连接提取2183曲面片，面数未删除；分片后的开放边8582不能当作原始开放边。

104片无法可靠区分外皮/加强片，1694片为平面片候选，385片为闭合体候选。1302片完成不相邻面范围的相交检查，881片因时间预算标partial；对象关系达到5000对上限亦标partial。诊断46.78秒完成，源文件前后SHA-256相同：`dd849d64037b1eb148fbd42da42bcc791b287bb14da07a0d6d51337d4a4f1b8e`。

证据：`output/real_wing4/diagnosis.json`、`real_validation.json`。没有盲目逐三角形加厚，也未生成伪称成功的Regular结果。后续需明确104片用途、恢复适当曲面分组并处理重复/分支拓扑。

因此“真实Cura Surface专用机翼STL保留外形与内部结构并经普通切片器验证”的首个目标**未完成**。现有样本为Bambu工程3MF，不能替代原始STL与原Cura路径的全部验收。
