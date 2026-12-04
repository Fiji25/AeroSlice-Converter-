> 历史文档：下文保留旧版流程及其验证条件。0.3.0 当前默认与验证范围见 [本版说明](release_0.3.0.md) 和根目录 README。

# AeroSlice Converter 0.2.5

## English

1. Extract the complete Windows ZIP and launch AeroSliceConverter.exe. Keep the adjacent _internal folder.
2. Import the original Surface STL or geometry 3MF. Select **连续薄壁（层高由切片器设置）**, followed by **Even-Odd 转换**.
3. Set Surface parts to **自动判断** and keep double-sided reconstruction enabled. Mark existing solid parts **保留闭合实体**.
4. Enable **优化连续薄壁（减少碎段）**. For an upright part with an existing flat bottom rim, optionally enable **保留原始平底（改善首层接触）**.
5. Choose the output directory and click **一键转换并导出**. A matching completed conversion is reused. Desktop export writes the selected model format directly into that directory. Geometry 3MF carries model data and units. Printer and filament settings are chosen in your slicer.
6. In Bambu Studio, choose Even-Odd. The validated comparison used P1S / 0.4 mm nozzle, Arachne, 1 wall, 0.45 mm line width, 0.20 mm layer and first-layer heights, 100% reconstructed material infill and 0 top/bottom layers. Inspect skins, ribs and first-layer adhesion before printing.

Material thickness in AeroSlice controls geometric wall thickness. Printing width and heights are chosen in the slicer. Rebuilding moves the exterior by approximately half the selected thickness, so check fitted joints. Travel and short paths depend on the model and slicing settings.

The initial selection is layered reconstruction. Layered output requires matched reconstruction and slicing heights, including the first layer. Use the original Surface file when rebuilding.

## 中文

1. 完整解压 Windows 压缩包，启动 AeroSliceConverter.exe，并保留旁边的 _internal 文件夹。
2. 导入原始 Surface STL 或几何 3MF，选择 **连续薄壁（层高由切片器设置）** 和 **Even-Odd 转换**。
3. Surface 零件选择 **自动判断**，启用双侧薄壁。已有实体选择 **保留闭合实体**。
4. 勾选 **优化连续薄壁（减少碎段）**。原始底边平整、按原 Z 方向摆放的零件，可勾选 **保留原始平底（改善首层接触）**。
5. 选择输出目录，点击 **一键转换并导出**。已有匹配的转换结果时直接复用。桌面流程按所选格式直接保存模型。几何 3MF 保存模型和单位，打印机及耗材参数在切片器中选择。
6. 在拓竹中使用奇偶切片。本次对照参数为 P1S、0.4 mm 喷嘴、Arachne、1 圈墙、0.45 mm 线宽、0.20 mm 层高和首层、材料区域 100% 填充、顶底 0 层。打印前检查外皮、筋板刀路和首层接触。

转换器的材料厚度决定模型的几何壁厚。打印线宽、层高与首层高度在切片器设置。外轮廓约向外增加半个几何壁厚，拼接位置需要核对尺寸。实际空驶和碎段数量受模型及切片参数影响。

软件初始选中逐层方式。逐层成品的打印层高及首层须与重建层高一致。重新重建时应导入原始 Surface 文件。
