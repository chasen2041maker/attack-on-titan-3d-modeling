# 希干希纳 · 15.1 修正复核

对应《修正后复验》第 4 节第 2 步。源码从 `world-v15` 的 `b8b3aa6` 单独分支，原版作为改前参照。无需第十七版原型。

## 查看成果

1. 打开 `index.html` 选择机位，拖动分界线，或选「并排」「只看新版」。按左右方向键换图。选中滑块时方向键移动分界线。点击「全部并排查看」可向下滚动查看所有对照。
2. 选「水闸正面」「东岸看水闸」可切换开、闭状态。「开闭对照」左右都取自修正版，方便看闸板的升程。
3. Windows 使用 Blender 4.5.17 LTS。双击 `Start-Walk.cmd`，鼠标放到三维视图，按 F6 进入步行。WASD 移动，鼠标转向，Esc 退出，数字 0 跳到北水闸，F1 到老栎，F2 到磨坊，F3 到南门外。单独打开 `.blend` 时没有启动脚本注册的临时按钮。
4. 双击 `Start-Detail.cmd` 打开精模。按 N 展开侧栏，选择「水闸」，点「开闸」或「闭闸」。步行版也可在退出行走后操作。切换机位或修改闸板后，若想保留自己的修改，请另存文件。
5. `Start-Preview.cmd` 使用材质预览。本版没有调整实时浏览标准。成品使用相对链接，保留 `fields-city.blend`、`fields-walk.blend`、`scenery.blend` 和 `walk/`，请勿只复制单个主工程。

## 复验

摄影与步行工程分别由 `v15/build.py` 的准备、城区、地表和组装步骤生成。代码读取原有 M4 资产和第十四版第 04 批地块。可在源码根目录以 PowerShell 运行下列命令，指定路径应替换为相应的已有输入和全新输出。命令只覆盖单城。

```powershell
$env:PYTHONPATH="v15;v14;v13/tools"
python -B v15/build.py --blender "$Blender" --m4 "$M4" --compact "$Compact" --output "$New"
foreach ($mode in 'walk','city') {
    & "$Blender" -b --factory-startup --disable-autoexec "$New/shiganshina-$mode.blend" --python-exit-code 3 -P v151/water/check.py -- "$New/water-$mode.json"
}
python -B v151/water/report.py "$New"
python -B v151/biomes/report.py "$Original" "$New" "$New/biomes"
New-Item -ItemType Directory -Path "$OldReview"
& "$Blender" -b --factory-startup --disable-autoexec "$Original/shiganshina-city.blend" --python-exit-code 3 -P v15/expose.py -- "$M4" "$OldReview" review Sluice Basin Ferry Sign Bird Oaks Tree
& "$Blender" -b --factory-startup --disable-autoexec "$New/shiganshina-city.blend" --python-exit-code 3 -P v15/expose.py -- "$M4" "$New" review LongRoad Highland Bird Oaks City Tree Vale Farm Ferry G1 G2 Sign Basin BasinOpen Sluice SluiceOpen
python -B v151/compare/album.py "$Original" "$OldReview" "$New"
python -B v151/compare/verify_ui.py "$New" "$New/对照图"
```

完整重建需要 Python、NumPy 和原工程素材。网页生成用 Pillow 校验图像，浏览器测试需要 Playwright 与 Chromium。查看已交付的网页不需要这些开发工具。旧版部分机位直接采用原有的 16 采样照片，另由原版模型补拍校对用图。重新渲染使用当前分支的 `v15/expose.py`，升降闸切换仅适用于修正版。
