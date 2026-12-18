# V14 希干希纳 · 全城分区与实走

第 07 批验证分区，第 08 批覆盖完整长线。本目录与 west、inside 同级。两版都从米制地块与原始资产装配，不打开上一批工程修补。

## 先看图，再进城

解压完整主包。打开 `index.html`，输入 H001 至 H966 任意楼号，地图会放大并圈出位置。点击照片放大，方向键翻页。第 07 批提供混合档与中档实测图，第 08 批有鸟瞰、晨昏、实走和原机位复拍。

双击 `Start-Walk.cmd`。移动鼠标看四周，WASD 行走，按住 Shift 快走。P 进入当前片区的路线，WASD 接管，Esc 退出，F6 重进。数字为主键盘。F7、F8 查看高处。

| 键 | 地点 | 按住 Shift 加数字 |
| --- | --- | --- |
| 1 | 主街 | H174 麦香面包铺 |
| 2 | 石桥 | H180 染布商行 |
| 3 | 小巷 | H198 陶器行 |
| 4 | 市集 | H206 书纸铺 |
| 5 | 内门 | H177 街坊人家 |
| 6 | 南门 | H186 商人宅邸 |
| 7 | 木轮作坊 | H172 渔家小院 |
| 8 | 弧墙后院 | H169 木工作坊 |
| 9 | 码头 | H191 铜匠工房 |
| 0 | 水闸 | H220 西街货仓 |

双击 `Start-Detail.cmd` 查看摄影工程。按小键盘 0 在相机视角和自由视图之间切换。也可直接打开 `shiganshina-city.blend`。如找不到本机 Blender 可设置环境变量 `BLENDER_EXE`。精模已嵌入图像，贴图镜像供编辑使用。

## 查楼、查物件和复现一处卡顿

- 精模按楼号查找，逐户设定见 `west_lots.json`。首批样板 120 栋沿用原主体，外部地块按结构特征复验。原始布置见 `plan.json`。
- 步行档读 `levels.json` 的 buildings 表。由楼号找到 cell 和各档对象，再读 cells 下相应档的 ranges，面索引左闭右开。十个室内常驻。第 08 批按格合并小物件，网格对象的 fixture_index 保留各原件名称、坐标和面区间。只在视图层改变显示，磁盘与内存保留各档数据。
- `props.csv` 可用表格软件打开，按类别、变体、位置查找。新增 WI_ 开头的 180 个物件均可在精模当前文件内作为资产使用。原样板 138 个按原始库及原始落点计。室内入口、通道与家具位置在 `rooms.json`。
- `walk_bench.json` 中的 routes 提供实际测试线。按段名查 walk 对应的 frames_ms、changes、crossings。以 frame 定位发生切换的时刻，按 eye_m 和楼号反查该处单元。物理检查报告另见 `walk_probe_walk.json` 和 `walk_probe_city.json`。可用 `--segments west` 等参数单独复测一段。部分记录放在工程外，不可替代完整记录。
- 建筑分辨率以 H、M、L 标记。移动时往前方预取，出格后延迟回收，部分重点格停步切精档。远处墙线、桥与城市轮廓常驻。步行版 F12 使用中档。最终出图从精模取景。第 08 批精模将主墙按原有半径延伸至 X 为 ±838 m 处。墙外 810 棵榆树使用 6 套共享网格，可在大纲视图搜索 BD_Elm_。郊外用于接景，未开放全图。

## 读懂测速结果

手动漫游由 60 Hz 的输入计时器驱动。报告里的 fps 是逐帧执行碰撞、分区、绘制和显卡读回得出的吞吐量，不能当作显示器实际帧率。第 08 批首帧 112.87 ms，跨格最长 22.27 ms。精模与步行程序分开测，精模的材质预览仍超过 66 ms。仓库报告里的 shots 图片链接指向解压后的同级文件夹，图册和具体图像只在交付包内。

## 独立重建和回装

在仓库根目录使用 PowerShell。沿用第 05 批所需的 Blender 4.5.17、Python 和 NumPy 环境。先设定 `$Blender` 可执行文件、原始样板 `$M4` 和紧凑地块目录 `$Compact`。Out、Proof 是新建的两个空输出目录，Pack 在二者以外。需要重测 07 时将 Edition 设为 7。不要并行运行多项显卡测试。

```powershell
$env:PYTHONPATH = "v14;v13/tools"
$Edition = 8
$Tool = "v14/city"
python -B "$Tool/build.py" --edition $Edition --blender $Blender --m4 $M4 --compact $Compact --output $Out
python -B "$Tool/build.py" --edition $Edition --blender $Blender --m4 $M4 --compact $Compact --output $Proof --compare $Out
python -B "$Tool/reopen.py" $Blender $Out
python -B "$Tool/walk/run.py" $Blender $Out $Out --input-only
python -B "$Tool/walk/run.py" $Blender $Out "$Out/medium" --all-medium --smoke
if ($Edition -eq 7) {
    python -B "$Tool/walk/run.py" $Blender $Out $Out --smoke
} else {
    python -B "$Tool/walk/run.py" $Blender $Out $Out
}
python -B "$Tool/walk/verify.py" $Out
python -B "$Tool/measure.py" $Blender $Out
python -B "$Tool/measure.py" $Blender $Out --fast-only
if ($Edition -eq 8) {
    & $Blender -b --factory-startup --disable-autoexec "$Out/shiganshina-city.blend" --python-exit-code 3 -P "$Tool/render.py" -- "$Out/shots" City G1 Evening G2
    & $Blender -b --factory-startup --disable-autoexec "$Out/shiganshina-city.blend" --python-exit-code 3 -P "$Tool/render.py" -- "$Out/shots" G3 G4 G5 G6 v12_ref_10 v12_ref_20 v12_ref_extra_14 v12_ref_extra_23 v12_ref_extra_33 Gateway Reverse Return Yard room05 Cannon SouthBattery Rose Wheel Sluice --preview --percent 75 --samples 12
}
python -B "$Tool/metrics.py" --output $Out
python -B "$Tool/gallery.py" --output $Out
python -B -m pytest -q -p no:cacheprovider v14
```

核对原始 JSON 并将此次结果写入输出目录 report.md。历史记录分别在 [第 07 批报告](report-07.md) 和 [第 08 批报告](report-08.md)。打包后将主包和纹理镜像解压到新路径。Restored 为新路径内的主包目录。

```powershell
python -B "$Tool/pack.py" --output $Out --m4 $M4 --target $Pack
python -B "$Tool/build.py" --edition $Edition --blender $Blender --output $Restored --verify-only --compare $Out
python -B "$Tool/walk/verify.py" $Restored
```

之前输出全部保留。如遇性能退步，可直接使用上一批独立主包。三墙全图批量生成前保留[独立复核步骤](../../v13/docs/pre_world_review.md)。
