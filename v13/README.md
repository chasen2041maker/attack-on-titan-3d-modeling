# 希干希纳 · 第十三版

**M3 内门街区材质与光照，等待确认**　[下载完整工程](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/shiganshina-v13-m3.zip) · [图集与实测](docs/reports/M3.md) · [材质来源](docs/materials_m3.md) · [双玫瑰特写](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/morning_Garrison.png)

1. **先看正式图。** 完整解压，用浏览器打开 `M3/index.html`，可断网使用。按 1–6 选机位，7 看双玫瑰。选择滑动对照，在同一构图内比较晨光和夕照。点图放大，材质板可在原片尺寸下看木纹、窗内陈设、水位线和陶瓦。
2. **进入街区。** 安装 Blender 4.5.17 LTS。在 Windows 下双击 `Start-Walk.cmd` 看清晨，或 `Start-Walk-Evening.cmd` 看傍晚。鼠标放在视口上按 F6，用 WASD 和鼠标移动，Esc 退出步行。行走中的 1–4 跳转到四个地面位置。停止后可在视口顶栏点“双玫瑰”。
3. **看材质和光。** 默认中档实体模式只显示材质底色，两份工程看起来相同。Z 菜单的“材质预览”使用工作室光，玻璃显示为带亚麻视差的不透明窗面。停步后按 Z 选择“渲染”查看真实透光与场景灯光，F12 渲染当前选定的相机，包含高度雾和调色。走动不会移动相机。用 `shiganshina-m3.blend` 或 `shiganshina-m3-evening.blend` 可直接检查模型，需保留整包相对路径。

本轮保留 M2 的 120 栋建筑和街道。生活道具、炊烟和 v12 同机位对比在 M4，待 M3 确认。

**M2 内门白模街区已确认**　[下载白模](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m2/shiganshina-v13-m2.zip) · [七张图和制作报告](docs/reports/M2.md) · [步行说明](tools/aotgen/walk/README.md)

本轮看 200 × 200 米的街区布局和比例。解压后打开 `index.html`，可切换六个机位、量测图和地块地图。输入楼号即可查看用途和尺寸。白模通过浅色材质区分木构、墙身和水面，正式贴图安排在 M3。

**在 Windows 上步行**　安装 Blender 4.5.17 LTS 后双击 `Start-Walk.cmd`。鼠标移到 3D 视口，按 F6 开始。WASD 移动，鼠标转向，Shift 快走，数字键 1 至 4 切换主街、石桥、背巷和集市，Esc 退出步行。直接打开 `shiganshina-m2.blend` 可检查模型和相机。主文件引用同一包里的 48 个资产库，请保留全部子目录。

**M1 单栋立面打样已确认**　[完整工程和四张图](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m1/shiganshina-v13-m1.zip) · [制作报告](docs/reports/M1.md) · [材质和来源](docs/materials_m1.md)

完整解压后打开 `index.html`，点图可放大。用 Blender 4.5.17 LTS 打开同级的 `apothecary.blend`。请把 `v13/` 和 `textures/` 连同主文件一起保留。打开已有工程无需安装 Python 或运行脚本。默认显示实体颜色。鼠标中键旋转，滚轮缩放，Shift 加中键平移，小键盘 0 切换相机，F12 渲染。

首层为药剂铺，上面两层为住宅。橱窗后有实物布景。远处树线用作摄影背景。本节点只看单栋，尚无街区漫游。

**M0 契约与选址已确认**　[报告](docs/reports/M0.md) · [选址](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/site.png) · [实景和色板](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/art_board.png) · [离线审阅包](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m0/shiganshina-v13-m0.zip)

- [契约](docs/contracts.md)规定规格、资产、插槽、材质、碰撞和单元的接口。[决策记录](docs/decisions.md)区分设定、实测与提案。
- [美术圣经](docs/art_bible.md)记录参考来源、光照、风化和验收方式。[镜头清单](docs/golden.md)列出六个新镜头和五个旧机位。
- [任务书](../docs/v13_codex_brief.md)列出了各阶段的交付范围。样板街区与单栋打样使用独立目录。

## 重建 M3 晨昏街区

在仓库根目录运行。将 `$bl` 设为 Blender 4.5.17 LTS 的程序路径。系统 Python 与 Chromium 的准备方法见下方单栋说明。默认按清单校验和下载素材，离线构建时将 [M3 贴图镜像](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m3/textures-v13.zip) 分别解压至两个新目录中，使每个目录包含 `textures/`，并在第一和第二条命令末尾加 `--offline`。请保留第十二版与此前里程碑目录。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M3 --seed 845 --out ../m3-rebuild
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M3 --stage build --seed 845 --out ../m3-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_day.py -- ../m3-rebuild ../m3-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/texels.py -- ../m3-rebuild ../m3-density.json
Push-Location v13/tools
python -B -m aotgen.qa.release_day ../../../m3-rebuild ../../../m3-downloads
Pop-Location
```

第一条为完整流程，也可以在相同目录依次执行 `--stage build`、`--stage render`、`--stage report`。仅重新拍摄部分画面可加 `--stage render --preset evening --shots G1 Garrison`，其中 `--preset` 可选 `morning`、`evening`、`both`。查看页和打包都要有 14 张原片及其匹配的 JSON。完整流程需 CUDA 与可用的 Windows 图形桌面。加 `--export-layer` 可在独立目录重建关闭增强层的材质。打包命令只接受空目标目录，生成整包及独立贴图镜像。

## 重建 M2 内门白模

在仓库根目录运行。将 `$bl` 设为 Blender 4.5.17 LTS 的程序路径。系统 Python 需装好下文的 jsonschema 与 Playwright，并准备 Chromium。白模无需下载贴图。完整构建会用 CUDA 出图，随后在独立进程中测试加载和 GPU 绘制，需有可用的 Windows 图形桌面。仅检查几何和工程时可加 `--stage build`。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M2 --seed 845 --out ../m2-rebuild
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --milestone M2 --stage build --seed 845 --out ../m2-second
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_block.py -- ../m2-rebuild ../m2-second
```

第一步的 `all` 也可分开执行 `build`、`render`、`report`。在 `render` 末尾加 `--shots G1 G3` 可重拍指定镜头。整套审阅页需要 G1–G6 和 Measure 的原片及记录。第三条命令比较两份清单和导航数据，重开第一份工程，核验外链、网格与变换，再重走固定路线。

## 重建单栋

从仓库根目录运行，设置 `$bl` 为 Blender 4.5.17 LTS 可执行文件路径。系统 Python 环境见下文，另用 NumPy 2.5.0 生成风化遮罩。量测标注用 Playwright 1.61.0 和 Chromium，需在系统 Python 中准备好并执行 `python -m playwright install chromium`。生成器使用全新空场景。选择新的输出目录，避免覆盖已交付文件。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target facade --stage all --seed 845 --out ../m1-rebuild
```

默认按清单下载和校验素材。可预先把 [textures-v13.zip](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m1/textures-v13.zip) 解压至输出目录，使其包含 `textures/`，然后在命令末尾加 `--offline`。完整工程已含贴图。默认 CUDA，需用 CPU 时加 `--cpu`。

| `--stage` | 作用 |
|---|---|
| `assets` | 生成链接库并检查装配，保留库 |
| `assemble` | 复用同种子库，校验并保存主文件 |
| `build` | 生成库、清单和工程，跳过渲染 |
| `render` | 复用库出图，可用 `--shots roof` 单独重拍 |
| `report` | 按当前机位核对现有图和记录，更新测量报告及完整图集 |
| `all` | 生成工程、渲染、量测和图集 |

用两个独立输出目录核查重建和迁移。第二份只需运行 `--stage build`。下列命令会重开第一份，检查相对路径、图像解码并比较两份清单和重开后的场景。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/tools/aotgen/qa/verify_facade.py -- ../m1-rebuild ../m1-second
```

## 本地复核

在仓库根目录运行。测试环境为 Python 3.13、jsonschema 4.26.0、pytest 8.4.2、Ruff 0.15.21。使用本机 Python 的 jsonschema 做离线 Draft 2020-12 校验。Blender 入口也调用 PATH 上的系统 Python，保持 Blender 自带环境原样。

```powershell
python -m pytest -q v13/tools/aotgen
ruff format --check v13
ruff check v13
python v13/build.py --stage spec --target sample_block --seed 845 --out ../m0-check --plan 景点/plan.png
```

等效的 Blender 调用如下。将 `$bl` 指向指定的 4.5.17 LTS 可执行文件。

```powershell
& $bl -b --factory-startup --disable-autoexec --python-exit-code 2 -P v13/build.py -- --target sample_block --stage spec --seed 845 --out ../m0-check
```

两种入口均只读取文本规格，输出 `build_manifest.json`、`bench.json` 和 `bench.md`。后两份只列预算和待测标记。可选 `--plan` 使用旧版原始 PNG 底图，额外输出自包含的 `site.html`。本版选址图按已核对的镜头与路网标注，调整选址后须重审文字和指引线。可用 `--spec` 指定另一份规格目录做参数试验，校验仍遵循本版契约。脚本不读旧工程。

[一次性提取器](tools/aotgen/qa/extract_v12.py)留作测量记录，不属于构建流程。原位参数与 42 台框外相机已存入 [golden.json](spec/cameras/golden.json)，无需再次运行。
