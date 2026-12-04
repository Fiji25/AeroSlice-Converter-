# AeroSlice Converter 0.2.5

## English

This December 2, 2026 comparison uses the original Fuselage 3-p3 and Wing 2-p3 Surface files. Continuous reconstruction extracts a Standard Marching Cubes unsigned-distance surface with bounded decimation. Source-point coverage, remote-void samples, closed topology and all-face self-intersection checks pass. There is no global mesh smoothing or short-toolpath deletion in the delivered algorithm.

The comparison fixes Bambu Studio 02.09.01.70, P1S / 0.4 mm nozzle, Even-Odd, Arachne, 1 wall, 0.45 mm line width, 0.20 mm layer and first-layer heights, 100% material infill and 0 top/bottom layers. Original flat-base preservation is enabled on both old and new models. Loaded slicing settings compare equal, and all compared G-code files include their end marker. Neither model has a wholly missing source layer.

| Model | Linear XY travel | Retractions | Independent runs below 1 mm | Sampled uncovered source length |
| --- | ---: | ---: | ---: | ---: |
| Fuselage 3-p3 | 549.41 → 542.39 m | 33,756 → 33,088 | 1,853 → 1,786 | 12.793 → 10.083 mm |
| Wing 2-p3 | 510.15 → 491.07 m | 22,036 → 16,958 | 1,927 → 1,783 | 4.499 → 3.627 mm |

Runs are continuous deposited XY paths separated by travel or retraction. Individual short G1 commands along a continuous curve are counted separately as extrusion commands. Travel includes linear XY wipe motion, excludes startup, shutdown and spiral Z-hop arcs. Coverage samples original section curves at a 0.10 mm pitch against commanded bead footprints, with a 0.03 mm allowance.

Geometry thickness is 0.45 mm with requested 0.10 mm reconstruction resolution. Geometric volumes change by less than 0.03% on these samples. Wing predicted material use rises from 52.31 g to 54.85 g, and model printing time rises from about 6 h 18 min to 6 h 28 min, as its slicer-generated walls and infill change. Small local gaps remain. This comparison does not measure physical print quality or yield.

119 source tests passed. The final Windows GUI EXE imported Fuselage 3-p3, reconstructed once and saved twice through the actual buttons, reusing the result. Its STL matches the compared STL by SHA-256. Frozen CLI tests converted synthetic through-hole STL and 3MF inputs and verified closed serialized results. Mac build and launch files are supplied in source, with native Mac execution still pending.

## 中文

本次在模型重建阶段改用标准 Marching Cubes 提取无符号距离场曲面，再做受限减面，改善细小起伏导致的薄壁走线分裂。成品仍经过全部源顶点和面心覆盖、远处空腔抽样、封闭性和全部三角面的自相交检查。

对照使用 Fuselage 3-p3 和 Wing 2-p3，几何厚度 0.45 mm、重建精度 0.10 mm，两边均保留原始平底。切片参数完全相同，采用拓竹 02.09.01.70、P1S、0.4 mm 喷嘴、奇偶、Arachne、1 圈墙、0.45 mm 线宽、0.20 mm 层高及首层、材料区域 100% 填充、顶底 0 层。两件均生成完整 G-code，有原始截线的层均有挤出走线。

上表从左到右分别为线性 XY 空驶、回抽次数、小于 1 mm 的独立打印段和抽样漏线总长。独立打印段由空驶或回抽分隔，连续曲线中的细小 G1 指令另行统计。空驶统计包含线性擦拭，排除起停脚本和螺旋抬升圆弧。截线每 0.10 mm 抽样，与 G-code 实际线宽覆盖比较，额外容差 0.03 mm。

机身空驶减少约 1.3%、回抽减少约 2.0%、小于 1 mm 的独立打印段减少约 3.6%。机翼分别减少约 3.7%、23.0% 和 7.5%。两件的抽样漏线总长也有下降。几何体积变化小于 0.03%，机翼切片预计耗材由 52.31 g 增至 54.85 g，模型打印时间约由 6 小时 18 分增至 6 小时 28 分。变化来自切片器重新生成的墙线与填充。局部小间隙仍存在，实物打印良品率尚待测量。

119 项源码测试通过。最终 Windows GUI EXE 实际导入机身，点击按钮转换一次、保存两次，验证了结果复用和模型目录直接导出。GUI 导出文件与上表切片文件哈希一致。冻结版 CLI 通过了合成带孔 STL 和 3MF 的转换及封闭性回读。源码包含 Mac 启动及构建文件，Mac 原生运行尚待验证。

成品哈希如下。

- Fuselage 3-p3  `db603395051ac68024dbecc09f81de3b928a0636a40b0a70fc7c95eff7de5e39`
- Wing 2-p3  `e1df35f45a7f95b2760b611d33dd25da99df9856797402a79d128b41e1d273af`
