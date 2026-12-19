# 从空目录重建 V15

在完整仓库根目录打开 PowerShell。使用装有 NumPy 的 Python（本地为 3.13）、Blender 4.5.17 LTS，以及两份已有输入。默认运行 16 步，生成步行和摄影两档，校验后输出离线方位图。无需先打开 Blender。

```powershell
$Blender = 'D:\Blender 4.5\blender.exe'
$Source = 'D:\三重城墙 工程\outputs'
$New = 'D:\复建记录\第十五版 01'
python -B v15/build.py --blender "$Blender" --m4 "$Source\第十三版\M4" --compact "$Source\第十四版-04" --output "$New"
if ($LASTEXITCODE) { throw "V15 构建失败，查看终端中最后一个步骤" }
```

把示例路径改成本机路径。相对路径从运行命令的位置解析，中文和空格可用。输出目录必须尚不存在，脚本会创建它和缺少的父目录。已经存在的目录即使为空也不会复用。输出请放在两个输入目录之外。

- `--m4` 指向完整的 M4 包。保留地块、导航、道具清单、`textures/` 与 `v13/assets/` 下的材质和模型。
- `--compact` 指向第十四版紧凑布局，读取 `plan.json` 和 `house_colliders.json`。准备阶段校验这两份文件的 SHA-256，并核对 M4 样板的 120 个地块。
- 生成器还需同一仓库里的 `v13/spec`、`v13/tools`、`v14` 和 `v15` 源码。无需第十四版全城大工程，也无需手工设置 `PYTHONPATH`。

## 结果与检查

1. 准备地块、路面遮罩和导航脚本，制作共享素材库 `scenery.blend`。分别重建两档城区和墙外地形。步行档先生成共用的高度数据与路线。
2. 组装 `shiganshina-walk.blend` 和 `shiganshina-city.blend`。每份都在新的 Blender 进程重开，报告为 `check-walk.json` 与 `check-city.json`。沿路线双向验证碰撞、门洞与地形衔接，记录到 `probe.json`。
3. 在 `exchange/` 导出 10 个静态样品的 FBX 和 GLB，另开进程用 `--verify-only` 回读比对。详情见其中的 `manifest.json` 与 `report.md`。回读在 Blender 中完成，未经过 UE 编辑器。
4. 输出 `anchors.json` 和 `atlas.html`。方位图展示地理规格，未铺设全境网格。图册、压缩包与跨目录复建比对另行处理，单独重建时方位图中的图册链接可能没有相应文件。

在 PowerShell 中运行 `$env:BLENDER_EXE = $Blender` 可指定自定义安装路径。随后运行 `& "$New\Start-Walk.cmd"` 进入步行版，精细摄影用 `& "$New\Start-Detail.cmd"`。保留同级 `fields-*.blend`、素材库和 `walk/`，迁移时复制整个目录。

## 按需附加

在同一条 Python 命令末尾追加以下选项，可同时使用。两项都选时先出图再测速。

| 选项 | 运行内容 | 输出 |
| --- | --- | --- |
| `--render` | 需要 CUDA。摄影档先做 4 张正式图（100%，采样上限 512），再做 13 张审阅图（75%，16 采样） | `frames/` 中每个镜头各有一份 PNG 和 JSON |
| `--benchmark` | 需要可用的图形桌面。启动步行版做输入、视点与行走测量，由测速脚本校验模型、路线和帧数据 | `walk_input.json`、`walk_bench.json` |

默认步骤还导出独立老栎 `hill-oak-v15.blend` 并只读重开核对，写入 `oak.json`。选 `--render` 后生成同级离线图册 `index.html`。其中回看旧城区的链接需兄弟目录 `第十四版-08`，复核报告由完成实测的交付包单独提供。选 `--benchmark` 时，走测后另测精模 27 机位的实体与材质预览，数据保存在 `viewport.json`。

正式镜头为 Tree、Oaks、Mill、Bird。审阅镜头为 Highland、Harvest、Crest、Farm、Vale、MillClose、LongRoad、Dawn、G1、G2、Evening、City、Rose。

全部所选步骤通过后，终端打印 `V15_BUILD_OK` 和路径。参数错误返回 2，子进程报错、超时或关键产物缺失时返回 1 并停止，已有结果保留。普通步骤每步限时 1 小时，每批渲染 6 小时，测速 4 小时。修复原因后换一个新目录重新执行。

只检查入口可运行 `python -B v15/build.py --help`。执行 `python -B -m pytest -p no:cacheprovider -q v15/test_build.py` 会用临时目录与子进程替身测试调度、路径和错误处理，不启动 Blender。


## 复核与本地打包

重建时用两个不同的新目录重复相同命令。以下假定第一目录已完成全部离线镜头和实机测量，第二目录已完成默认构建。将 $Other 指向第二目录，$City 指向旧版全城图册目录，$Archive 和 $Restore 指向尚不存在的压缩包与检查目录。第三个独立样本也可用同一命令在另一份副本上核对。

```powershell
$env:PYTHONPATH = "v15;v14;v13/tools"
python -B v15/checks/compare_builds.py "$New" "$Other"
python -B v15/checks/visit.py "$New" "$New/visits.json"
python -B v15/gallery/album.py "$New"
python -B v15/evidence.py "$New"
Copy-Item -LiteralPath v15/README.md,v15/BUILD.md,v15/review.md -Destination $New
python -B v15/deliver.py "$Archive" --folder "$New" --m4 "$Source/第十三版/M4" --previous "$City" --extract "$Restore"
```

只在每条命令返回 0 时继续。打包器拒绝覆盖已有压缩包和已有解压目录。包内校验单追踪每个载荷文件，包外校验单追踪整个 ZIP。可用以下两条命令分别复测已解压副本和输入设备。

```powershell
python -B v15/probe_route.py "$Restore/第十五版" "$New"
python -B v15/performance/run.py "$Blender" "$Restore/第十五版" --input
```

只对比视口纹理限制和交互采样时，使用下面的附加命令。它将视口纹理上限改为 512，EEVEE 预览设为 1 采样，不写入模型、全局偏好或默认测速记录。读取 viewport-limited.json 时需与同版本 viewport.json 分开对照。

```powershell
python -B v15/performance/measure.py "$Blender" "$New" --limited
```
