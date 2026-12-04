# AeroSlice Converter 0.2.5

## English

The December 2, 2026 build improves continuous thin-wall reconstruction before slicing. Enable **优化连续薄壁（减少碎段）** with the continuous method. Standard Marching Cubes extracts the unsigned-distance surface, followed by bounded decimation and structure, cavity, topology and self-intersection checks.

With identical Bambu P1S Even-Odd / Arachne settings, Fuselage 3-p3 travel decreased 1.3%, retractions 2.0% and independent deposition runs shorter than 1 mm 3.6%. Wing 2-p3 travel decreased 3.7%, retractions 23.0% and sub-1 mm runs 7.5%. Sampled source-curve coverage improved on both. Wing estimated filament use increased 4.9% and model printing time increased 2.4%. These results cover two-model G-code comparisons. Physical printing has yet to be checked.

Continuous geometry leaves printing heights to the slicer. Optional **保留原始平底（改善首层接触）** restores eligible flat bottom rims. The initial reconstruction selection is layered. For continuous output, explicitly choose the continuous method and Even-Odd.

119 source tests passed. Details are in the [validation report](reconstruction_optimization_0.2.5.md). Apple Silicon launch/build sources are included in the source archive. Native Mac execution remains unverified.

## 中文

2026 年 12 月 2 日构建在切片前优化连续薄壁重建。选择连续方式，启用 **优化连续薄壁（减少碎段）**。算法从无符号距离场直接提取曲面，再执行受限减面、原始外皮和筋板覆盖、空腔抽样、封闭性及全部三角面的自相交检查。

同一组拓竹 P1S 奇偶 / Arachne 设置下，Fuselage 3-p3 空驶下降约 1.3%、回抽下降约 2.0%、小于 1 mm 的独立打印段下降约 3.6%。Wing 2-p3 相应下降约 3.7%、23.0% 和 7.5%。两件的原始截线抽样覆盖率均有提高。机翼预计耗材增加约 4.9%，模型打印时间增加约 2.4%。本次对照覆盖这两件模型的 G-code，实物打印仍待验证。

连续方式的层高与首层由切片器设置。平底件可启用 **保留原始平底（改善首层接触）**。软件启动时选中逐层方案，需要连续成品时请手动切换到连续薄壁和 Even-Odd。

119 项源码测试通过。[验证报告](reconstruction_optimization_0.2.5.md)记录完整条件及限制。源码包包含 Apple Silicon 启动和构建文件，原生 Mac 执行仍待验证。
