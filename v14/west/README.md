# V14 · 05　西街与南弧

主体为西部到内门的环线。分别按 1–7 查看南门、运输街、木轮作坊、染坊、庭院、住宅、内门。facades.json 列出结构签名和近邻，west_lots.json 保存实际构建数据。plan.json 仍是第 02 批基线。沿河精细漫游保留在第 04 批。

## 使用和查楼

解压主包，双击 `index.html`。可以在地图上输入 H174 或 174 并定位。点机位圆点切换视图，左右键翻图。相册只使用本目录资源。需要走进街区时用 `Start-Walk.cmd`，P 导览，WASD 移动，鼠标转头，Shift 加速，Esc 退出，F6 重进。精模用 `Start-Detail.cmd` 或直接打开 `shiganshina-west.blend`。内嵌贴图，外部镜像只用于单独编辑。若 .cmd 找不到 4.5 版 Blender，可将 BLENDER_EXE 环境变量指向实际可执行文件。

## 本地复现

在仓库根目录用 PowerShell。需 Python、NumPy 和项目原用的 Blender 4.5.17，渲染实测用 CUDA。M4 是原样板资产目录，Compact 是第 02 批经确认的紧凑地块目录，也可用第 04 批目录内未改的 plan.json 和 house_colliders.json。程序不加载前一批 .blend。Out 和 Proof 指向两个不同的新空目录，Pack 在两者之外。测量期间不要并行使用显卡。

```powershell
$env:PYTHONPATH = "v14;v13/tools"
$Tool = "v14/west"
python -B "$Tool/build.py" --blender $Blender --m4 $M4 --compact $Compact --output $Out
python -B "$Tool/build.py" --blender $Blender --m4 $M4 --compact $Compact --output $Proof --compare $Out
python -B "$Tool/reopen.py" $Blender $Out
python -B "$Tool/walk/run.py" $Blender $Out $Out --input-only
python -B "$Tool/walk/run.py" $Blender $Out $Out
python -B "$Tool/walk/verify.py" $Out
python -B "$Tool/measure.py" $Blender $Out
python -B "$Tool/measure.py" $Blender $Out --fast-only
& $Blender -b --factory-startup --disable-autoexec "$Out/shiganshina-west.blend" --python-exit-code 3 -P "$Tool/render.py" -- "$Out/shots" Haul Wheel Dye Yard Lane Bow
& $Blender -b --factory-startup --disable-autoexec "$Out/shiganshina-west.blend" --python-exit-code 3 -P "$Tool/render.py" -- "$Out/shots" Chart Row Fair Stitch Carts --preview --percent 67 --samples 12
python -B "$Tool/metrics.py" --output $Out
python -B "$Tool/gallery.py" --output $Out
python -B -m pytest -q -p no:cacheprovider "$Tool"
```

检查本次输出的 bench.json、viewport.json、load-*.json 和 walk_probe_*.json 后，用此次实测数值编写 $Out/report.md。版本记录见 [report.md](report.md)。打包命令为 `python -B "$Tool/pack.py" --output $Out --m4 $M4 --target $Pack`。解压后再执行 `python -B "$Tool/build.py" --blender $Blender --output $Restored --verify-only --compare $Out` 检查搬移。

验收清单分别检查几何、材料、镜头、楼号映射、UV、纹理和路径。不能以游戏帧率解读离线成片。地块、用途与陈设采用场景推定。本次仅制作希干希纳。
