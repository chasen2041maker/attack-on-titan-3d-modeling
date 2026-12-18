# 03 批 · 两门主街步行

## 入口

双击交付目录的 `Start-Walk.cmd`，将鼠标放在三维画面里，按 **F6**。启动器只在本次 Blender 4.5.17 LTS 会话中载入控制器和材质色实体预览设置，退出后不改写个人偏好。若移动整包后找不到 Blender，可把 4.5.17 解压至包内 `blender-4.5.17-windows-x64`，也可设置 `BLENDER_EXE` 指向完整可执行文件路径。

- 鼠标转头，WASD 移动，Shift 快走。按 Esc、F6、回车或右键结束并保留视角。
- 步行时按主键盘数字行切换地点。1 从内门朝南出发，2 主街，3 南门，4 在外门外回望，5 和 6 分别仰看内外门徽。
- 7 和 8 进入内外门墙顶固定观景位，可以转头。按 WASD 回到对应门前，或按 1 至 6 直接落地。墙头布景位置为推断。
- 步行时仅开放两座城门和它们之间的主路。线形来自固定路线的三段折线，入口纵坐标为 +196 m 和 −202 m。身体圆盘半径 0.24 m，圆心距街中线最多 4.30 m。街边有树和车摊处还会受障碍限制。到边界时可退回或按数字键跳转。
- 直接打开 `.blend` 只进入 Blender 常规编辑。看高细节和材质请打开同目录的 `shiganshina-avenue.blend`。

## 重建与复测

以仓库根目录为当前路径。以下变量用于传入本机 Blender 可执行文件 `$bl`、03 批已有交付目录 `$folder`、独立复验目录 `$review`。首次整体重建时上级 `build.py` 已生成导航数据和两份射线报告，不用重复执行对应步骤。

```powershell
$nav = "v14/avenue/walk"
$env:PYTHONPATH = "$(Resolve-Path v14);$(Resolve-Path v13/tools)"
python -B -m pytest -q -p no:cacheprovider $nav
python -B "$nav/package.py" $folder
python -B "$nav/run.py" $bl $folder $review --input-only
python -B "$nav/run.py" $bl $folder $review
foreach ($kind in "walk","avenue") {
    & $bl -b --factory-startup --disable-autoexec "$folder/shiganshina-$kind.blend" --python-exit-code 2 -P "$nav/probe.py" -- $folder "$review/walk_probe_$kind.json"
}
python -B "$nav/verify.py" $folder $review
```

`package.py` 只需 `plan.json`、`house_colliders.json`、`street_blockers.json` 和仓库内固定规格。复用原步行碰撞和路拱算法，将主街邻近轮廓及控制器复制到交付目录。保留原始 50 m 格基准，西侧幼树的中档树冠在肩部高度向外伸出，导航将该树二维包围按原方向放大 20%。

`run.py --input-only` 用独立 Blender 测试窗口的事件接口验证鼠标和键盘。常规 `run.py` 另开干净进程，先按不超过 0.2 m 的步距走完全程再返程，在样板南界来回六次，最后对每个预设横摇 13 角，同时导出中心视点。使用前台视口离屏绘制 1280 × 720，每帧读回像素同步显卡。帧时含碰撞和绘制，不含显示器刷新、窗口合成、按键轮询和截图落盘。显存为每秒左右一次的整卡抽样，含其他进程。轻量场景的几何常驻，跨格只增减碰撞数据，无法由此推算全城动态换模或材质预览的性能。

`probe.py` 分别在精模和步行文件的求值网格上建 BVH。每 0.1 m 检查中心和两侧，先验证准许站立的点有实际路面，再以 24 条偏移射线检查半径范围内的障碍。沿每一段中线和左右肩还在五个高度纵向查门板和墙。保守包围会在个别道具旁多留空隙。采样检验仅覆盖本批路带和给定网格精度。
