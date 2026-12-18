# M1 药剂铺 · 材质说明

目标是在晨光下分清灰泥抹痕、木梁纹路、门拱石材和单片陶瓦。局部磨损对应握持、敲碰和淋雨的位置。样板店、配色和使用痕迹均为本项目推断。见[美术圣经](art_bible.md)与[材质槽契约](contracts.md#4材质槽与贴图)。

## 外链图像与许可

[下载清单](../assets/textures/download_manifest.json)登记 18 张实拍表面图和两张环境图，每项包含原始网址、作品页、作者、许可页、字节数与 SHA-256。全部取自 Poly Haven，遵照其[素材许可说明](https://polyhaven.com/license)和 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)。下表链接可核对素材。只使用图像数据，未把站方预览图、网页内容、动画截图或第十二版资源用作贴图。

| 素材与作者 | 应用方法 |
|---|---|
| [Rough Wood](https://polyhaven.com/a/rough_wood) · Rob Tuytel | 老木梁、门板及褪色百叶。保留裂隙和起伏，换用栗木褐或旧漆色。 |
| [Fine Grained Wood](https://polyhaven.com/a/fine_grained_wood) · Rob Tuytel | 橱窗细木件、木塞和深色室内木件。用细纹区分手工刨削的边框。 |
| [White Plaster 02](https://polyhaven.com/a/white_plaster_02) · Rob Tuytel | 石灰和浅赭灰泥保留抹痕。灰缝、陶罐及细小有机物复用不同强度的细颗粒。 |
| [Worn Rock Natural 01](https://polyhaven.com/a/worn_rock_natural_01) · Dimitrios Savva 摄影，Rob Tuytel 处理 | 砌石、路面和泥土。逐片瓦借用其低强度颗粒与凹蚀，红褐色由瓦片变体给出，瓦缝和搭接由几何形成。小型叶片只借用微观变化。 |
| [Cast Iron Sheet](https://polyhaven.com/a/cast_iron_sheet) · Amal Kumar | 金属件。玻璃与发光芯只取弱微纹，以单独参数控制反射、透射或发光。 |
| [Rough Linen](https://polyhaven.com/a/rough_linen) · Rico Cilliers 处理，colormass 摄影 | 窗帘与药瓶绑带，改成米白亚麻色，使用布面高光。 |
| [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · Greg Zaal 原作，Jarod Guest 天空处理 | `T_Sky.hdr`，4K 天空照明素材。 |
| [Meadow 2](https://polyhaven.com/a/meadow_2) · Sergej Majboroda | `T_Meadow.hdr`，4K 远处地平线和玻璃环境反射素材。 |

两张环境图只供样板摄影棚使用，实际选择和混合由灯光脚本决定。每套表面使用 BaseColor、ARM 和 OpenGL 切线法线。宽度均为 2048 像素，亚麻图高 2052，其余高 2048。所有实拍原图按原始字节保存，材质里进行尺度和染色处理。制作脚本另烘焙一张 2048 × 2048 的项目自制风化遮罩，列入[烘焙索引](../assets/textures/bake_index.json)。这张图的来源为项目脚本，独立于外部素材许可。

## 重建与检查

整栋建模沿用 `v13/build.py`。下列命令只验证材质步骤，在仓库根目录下执行，`$dir` 指向发布包解压后的 M1 贴图文件夹。M1 贴图文件夹保留所有 21 张图和两份清单。系统 Python 要能导入 NumPy，单元测试另需 pytest。

```powershell
$env:PYTHONPATH = (Resolve-Path 'v13/tools').Path
$dir = Join-Path $PWD 'outputs/第十三版/M1/textures'
python -m aotgen.materials.prepare --out "$dir" --offline
python -m pytest -p no:cacheprovider -q v13/tools/aotgen/materials/tests
blender.exe -b --factory-startup --disable-autoexec --python-exit-code 5 -P v13/tools/aotgen/materials/tests/blender_materials.py -- "$dir"
```

首次没有镜像时去掉 `--offline`。准备脚本仅补齐缺失图像，下载超时或 SHA-256 不符会中止。若本地某张图损坏，先移至工作区备份，再重跑。离线模式允许重新烘焙自制遮罩，缺原图则报告缺少的文件。下载图、烘焙图和生成的场景仅随发布包分发。

[遮罩脚本](../tools/aotgen/materials/weather_bake.py)将固定资产种子 845 与纹理专用子种子相加，用局部随机序列和整数平滑插值烘焙三通道图像。布局种子变化不重绘表面。系统 NumPy 2.5.0 与本机 Blender 4.5.17 内置 NumPy 1.26.4 均测得 `cb756cd384024482086cf2f27c036a2a995385a39f25f8866abdb67fa6359eec`。

## 着色与使用边界

1. [色稿表](../tools/aotgen/materials/palette.py)按 31 个材料键提供逻辑槽、贴图组、sRGB 中间调、粗糙度、纹理反差、法线强度、风化量及重复率。库内为 `MI_` 变体。M1 未实际使用的城墙专用砌体和水面仅保留逻辑槽。贴图复用节省显存，近观叶、花、食品和玻璃仍为材质近似。
2. 所有原始表面由 UV0 驱动。LOD0 的基础映射约每 2 米循环一次，再按构件缩小颗粒或布纹。同一贴图组的颜色、粗糙度和法线保持相同尺度。木材底图原本纵向，映射旋转 90° 到 U 轴，切线法线的 XY 分量同步逆旋，木纹沿梁柱长边。这里是切向基变换，导出 DirectX 时仍需独立处理绿通道。
3. 导出底层从原图灰度和选定中间调生成基色，结合 ARM 的烘焙遮蔽与粗糙度。金属度按材料设定。BaseColor 按 sRGB 读取，ARM、NormalGL 和遮罩按 Non-Color 读取。图像和色稿足以重建底层，USD 或引擎侧须按目标格式烘焙或转译简化混合。M1 未导出 USD 或 UE 工程。
4. [模块烘焙](../tools/aotgen/materials/wear.py)对独立网格构建局部 BVH，五条半球射线在 0.34 米内估算遮蔽，邻面法线离散程度估算棱边。另向上探测 0.58 米内的突出梁或窗台。结果写入 `aot_wear` 顶点属性的 X、Y、Z 分量，随几何实例复用。其精度受顶点间距约束，不能识别相邻模块投下的遮蔽。室内与外墙以实景灯光另算投影。
5. [增强层](../tools/aotgen/materials/groups.py)把遮罩 R 通道的间断垂痕与上方遮挡结合，G 通道驱动大片色差，B 通道按面朝向和高度限制墙根苔斑。对应 `NG_RainStreaks`、`NG_MacroVariation`、`NG_Moss`。另由 `NG_Weathering` 叠加边缘提亮、檐下遮蔽和低处返潮。M1 样板以墙脚地坪为 Z 零点，后续变动高程时应以局部地坪重新计算。生成材质后、写入各链接库前，调用 `aotgen.materials.library.set_enhancement(False)` 可统一关闭，传入 `True` 恢复。该函数同时更新 `blender_enhancement` 与节点混合权重，跳过外部只读链接。
6. 橱窗用薄片近似，IOR 1.46 的菲涅耳权重控制正面光泽，透射光直通，避免有厚度的两层玻璃产生多重烛影。玻璃粗糙度基准为 0.029。药瓶保留折射。药柜和帘布由实际网格提供视差，M1 未建立假室内组 `NG_InteriorParallax`，也未叠加假室内图。
