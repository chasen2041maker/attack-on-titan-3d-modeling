# 04 批 · 河岸步行

双击交付目录的 `Start-Walk.cmd`，鼠标停在三维画面上，按 **F6**。先试 **3** 回望西码头，按 **5** 看桥洞，再按 **6** 看货栈。若想按顺序游览，按 **P** 从桥西出发，约 2 分 44 秒到达水闸。

- 鼠标转头，WASD 移动，按住 Shift 快走。导览中按 P 停在原地，按 WASD 或数字键立即接管。重新按 P 会从桥西出发。
- 主键盘数字行依次为 1 沿桥东行、2 桥东新街、3 回望码头、4 西岸石阶、5 西码头、6 东岸货栈、7 北水闸。若在道具旁受阻，可后退、侧移或按数字键换地点。
- Esc、F6、回车或右键结束步行并保留视角。手动移动与自动导览都按同一套碰撞和地面高度计算。眼高 1.65 m，身体半径 0.24 m。岸边通过两组楼梯出入各自的平台，均为每段六级。开放区域限于桥、两岸步行带、码头、东街试段与水闸前。船舱、水面、建筑与其余街巷不开放。两门主街请用 03 批启动器。
- 需要 Blender 4.5.17 LTS。换电脑后可将解压目录 `blender-4.5.17-windows-x64` 放到启动器旁，或把环境变量 `BLENDER_EXE` 设为可执行文件完整路径。常规启动不需要仓库、外部 Python 或网络。控制器仅作用于当前 Blender 会话。
- 步行版使用常驻的简化几何与实体材质色。看精细网格与渲染材质，请打开 `shiganshina-quay.blend`。直接打开模型使用 Blender 常规编辑模式。

## 离线重建与复验

在仓库根目录执行以下命令。`$folder` 指向 04 批交付目录，`$bl` 为 Blender 程序完整路径，`$review` 为复验结果目录。整体生成脚本已组装导航和测量两份网格，单独复验时可用下列命令重现。

```powershell
$nav = "v14/quay/walk"
$env:PYTHONPATH = "$(Resolve-Path v14);$(Resolve-Path v13/tools)"
python -B -m pytest -p no:cacheprovider -q $nav
python -B "$nav/package.py" $folder
python -B "$nav/run.py" $bl $folder $review --input-only
python -B "$nav/run.py" $bl $folder $review
foreach ($kind in "walk","quay") {
    & $bl -b --factory-startup --disable-autoexec "$folder/shiganshina-$kind.blend" --python-exit-code 2 -P "$nav/probe.py" -- $folder "$review/walk_probe_$kind.json"
    if ($LASTEXITCODE) { throw "BVH $kind" }
}
python -B "$nav/verify.py" $folder $review
```

`package.py` 使用仓库内固定街道规格，以及交付目录中的 `plan.json`、`house_colliders.json`、`street_blockers.json`。沿用 50 m 网格和共享的桥坡、路拱算法。四个台阶口与路缘石交汇处按真实铺装三角面取高，立柱横截面加入碰撞轮廓。导览绕开西码头的货物，跨桥东行至 X=184 m，回到东岸，经货栈通道往北至 Y=165 m，总长约 401.8 m。

`probe.py` 对两份模型分别构建 BVH，沿线每隔至多 10 cm 检验脚下落点，开放带另按 20 cm 网格采样。在每处可站立位置以 24 条偏移射线检查身体净空，中心线及左右两侧在五个高度水平扫查，另核验 24 个踏步的顶面、6 次撞栏时的人体净距。采样仅覆盖本批开放路段与设定分辨率。

`run.py --input-only` 在独立 Blender 窗口模拟按键和鼠标事件。常规 `run.py` 按每步至多 20 cm 走完整个往返，在 X=160 m 的新旧分界额外穿越六次，再对七处视点各测 13 个方向并输出中心截图。以 1280 × 720 离屏实绘，帧时包含碰撞、绘制和像素同步，不计窗口合成、输入轮询或保存截图。显存每秒抽样整卡用量。跨格时只增减碰撞数据，不能从本次成绩推算全城换模或材质预览的速度。
