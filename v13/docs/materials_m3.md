# M3　希干希纳内门街区材质

街区沿用 [M1 药剂铺的色稿和贴图](materials_m1.md)。墙面从白灰、熟石灰过渡到米黄和赭黄，窗扇有褪绿和蓝灰漆，屋面在砖红、烟熏红与晒褪的红褐之间变化。配色、侵蚀和水位痕迹均属建模推断。两套光照共用相同的材质库。

## 贴图与链接

[材质构建器](../tools/aotgen/materials/street.py)写出 37 个独立的 `MI_Street_*` 资产，覆盖十个基础类别与亚麻、叶片两个扩展类别。在原 28 种基础上，为城门增加 5 种带漆金属与银灰材质，为街路和井市增加 4 种分级铺石材质。每个库包含声明自身许可来源的同名 JSON。所有材质引用同一个 `T_SurfaceIndex.blend`，其中的图像通过相对路径指向工程的 `textures/`。移动作品时请保留主工程、`v13/assets/` 和 `textures/` 的相对目录关系。

| 来源 | 数量 | 作用 |
|---|---:|---|
| [M1 原图清单](../assets/textures/download_manifest.json) | 18 张表面图 | 木材、灰泥、石料、铁与亚麻。另有两张环境图，独立于表面计数。 |
| [M3 铺石清单](../assets/textures/street_manifest.json) | 3 张表面图 | Rob Tuytel 的 [Cobblestone Floor 01](https://polyhaven.com/a/cobblestone_floor_01)，沿用 [Poly Haven CC0](https://polyhaven.com/license) 许可。 |
| [中远景铺石](../tools/aotgen/materials/paving_mips.py) | 6 张缩小版 | 在 Blender 中从已验证的三张原图各自构建 400 和 168 像素图像。`paving_mips.json`随包记录来源、尺寸与校验码。 |
| [M1 遮罩](../assets/textures/bake_index.json) | 1 张 | R 为雨线，G 为大面积色斑，B 为苔斑。 |
| [M3 烘焙脚本](../tools/aotgen/materials/street_bakes.py) | 2 张 | 固定资产种子控制错缝瓦的高度、接缝及河面波纹。每次建库写入 `T_Terracotta.png`、`T_Ripple.png` 和 `street_bakes.json`，后者含尺寸和 SHA-256。 |

原图来自 CC0 素材，三个遮罩为项目自制。每组扫描包含 sRGB 的 BaseColor，以及按非颜色数据读取的 ARM 和 NormalGL。着色器从色图取明度调制色稿，ARM 的红、绿通道分别影响微观遮蔽与粗糙度，法线图影响反光与漫射。铺石沿世界平面每 1.5 米循环，避免路段接缝。其余基础图主要由 UV0 驱动。木纹方向取自构件 U 轴并补偿切线法线方向。色稿和反射参数详见 `street.SCANS`。

## 贴图密度

近景保留扫描图的细节。道路在切格前把世界 XY 写入 UV0，桥身、岸壁的垂直面改用局部切平面。中远景基础材料按目标密度调整，窗框木纹和石料颗粒的大小会随档位改变。铺石和瓦行有单独的物理尺寸，三档使用同一铺石周期和同一瓦行宽度。水纹与雨痕由增强层叠加。贴图密度不等于屏幕清晰度，具体取样请在图集中看原大图。

`density.json`随包提供按世界面积加权的统计。`actual`按连接到着色器的三个基础通道中最低图像分辨率和 UV 重复倍率计算，`uv0_only`忽略重复倍率。中景同时报告是否达到 256 px/m 下限及与 256 目标的偏差。`in_range_pct`在中景只统计严格等于目标的面积。门窗类统计还包括同栋其他木、玻璃、织物、金属和石材，没有逐个分离门扇。

## 观察重点

| 机位 | 材质表现与限制 |
|---|---|
| G1 主街 | 玻璃用前表面菲涅耳反射与直通透射。`NG_InteriorParallax` 按视线在切线平面的偏移量投射一层淡亚麻，近处室内的实际深度由窗后构件提供。 |
| G2 运河 | [水位与桥岸](../tools/aotgen/layout/waterfront_height.py)统一水位高度。苔斑控制湿痕边缘和岸石粗糙度。河面按至中心线的距离改变颜色，用多频波纹打散倒影，采用浑水近似，不模拟河床折射和流体运动。 |
| G3 背巷 | [局部遮蔽](../tools/aotgen/core/shelter.py)在精细模型的每个独立网格上烘焙。属性 `aot_wear` 记录 0.34 米内的半球遮蔽、局部法线离散程度和向上 0.58 米内的突出构件。独立网格之间的遮挡由场景照明另算。 |
| G4 井市 | 比较铁红篷布、米白亚麻、井壁石材及磨旧的木架。井台和街面用不同的暖灰色稿。 |
| G5 屋顶 | 坡面 U 沿屋脊、V 沿落水方向。每 1.97 米覆盖八排错缝瓦，使用压边高度与阴影图。近檐单独使用瓦片几何，屋面中段主要依赖法线起伏。 |
| G6 全景 | 主墙用跨砌块的矿物斑驳、长雨线和随高度增加的日晒褪色。沿街木构、墙面灰泥和屋顶色差在俯看时保持可读。 |

[共享组](../tools/aotgen/materials/groups.py)中，`NG_Weathering` 结合局部烘焙与离地高度，`NG_RainStreaks` 沿竖直面叠加檐下雨痕，`NG_Moss` 依据高度及朝向限制苔斑，`NG_MacroVariation` 结合实例差异与大块色斑。表面风化层在建库时可整体切换。为基础层重建时给 M3 命令添加 `--export-layer` 并使用新的输出目录。该模式保留扫描表面图和分级小图，省略全部五个增强组。实际引擎导出仍需转换着色器和法线约定。

基础层的 21 张扫描图另有 6 张中远景缩小版，合计 27 张。增强层另加 3 张烘焙遮罩，主工程再引用 1 张 HDR 天空。额外的环境参考原图保留在贴图镜像中。

## 离线复核

在仓库根目录使用 Blender 4.5.17 LTS。将 `$textures` 设为已解压的 M3 纹理目录，包含清单中的原图。测试在临时目录验证 SHA-256，分别建立两种材质库，检查实际输出端的图像连接、尺寸、共享外链、增强开关和重复烘焙的一致性。不会写回传入的交付目录。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/materials/tests/blender_street.py -- "$textures"
```
