# 三重城墙与希干希纳 · 第十二版

[完整 Blender 工程](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v12/attack-on-titan-v12.zip) · [高清相册](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v12/aot-gallery-v12.zip) · [单棵山丘大树](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v12/hill-tree.blend) · [保留的第十一版](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/tag/v11)

![王宫前庭](景点/27.png)

## 先选一种打开方式

下载上面的 ZIP 并完整解压。完整包已经包含独立树和相册。Windows 下建议一次只开一份工程。Blender 4.5.17 LTS 已实测。Git 用户需要 Git LFS，进入仓库后运行 `git lfs pull`。GitHub 自动生成的 Source code 压缩包可能只带模型指针。

| 想看什么 | 双击打开 | 到哪里找 |
| --- | --- | --- |
| 直接看高清图 | `gallery.html` | 33 张静帧，左右键切换，滚轮缩放，拖动平移，F 全屏，0 复位 |
| 转动整张地图 | `Start-World.cmd` | 默认 02 三重墙全境。03 王都、04 地下街、05 山丘、06 王宫前庭、09 王都街景、10 南市主街 |
| 沿街走进商铺 | `Start-City.cmd` | 默认 03 南市主街。04 面包房、07 酒馆、08 石桥、09 书店，02 和 05 看山丘大树 |
| 单独编辑大树 | [models/hill-tree.blend](models/hill-tree.blend) | 打开其他工程，点「文件 → 追加」，进入此文件，选「Collection → Hill Tree」。只选树干按 G 即可移动整棵树 |

若启动器找不到 Blender，可把 `blender.exe` 拖到对应的 CMD 文件上。另一个选择是把便携版解压到同级 `Blender` 文件夹中。启动器只为本次会话载入脚本，无需安装插件。macOS 和 Linux 可将命令中的 `blender` 替换为本机 Blender 4.5 的可执行文件路径，并在解压目录中运行其中一条。

```sh
blender --disable-autoexec models/attack-on-titan-world-v12.blend -P scripts/visit.py -- --overview
blender --disable-autoexec models/shiganshina-walk-v12.blend -P scripts/visit.py -- --street
```

## 看景与漫游

- 在三维画面里滚轮缩放，按住中键旋转，Shift 加中键平移。全境是正交视角，点顶部景点标签可以直达近景。需要切回透视时按小键盘 5。
- 在城区版的主街透视图按 F6，WASD 移动，鼠标环视，Shift 加速，Esc 结束并停在当前位置。移动时合并重复的鼠标刷新，停住后不再持续要求重绘。主街、四座桥和三家店可走通。复杂装饰和树枝的碰撞经过简化。
- 点击「选机位」后选景点，再按 F12 渲染。也可在普通透视图点「此处取景」，再按 F12 渲染自己的视角。F11 在渲染结果和工程间切换。顶部标签只改变浏览视角，F12 使用当前相机。
- 默认开启「分区浏览」，远处林地和街区按块显示。点这个按钮可以暂时同时载入所有浏览分区。个别视角远处的小物件会在靠近后出现，首次切场景可能暂停片刻。相册适合直接查看高清结果。
- 直接打开 [全境工程](models/attack-on-titan-world-v12.blend) 或 [米制城区工程](models/shiganshina-walk-v12.blend) 也可用 Blender 原生工具，不会载入分区切换、选机位和 F6 步行脚本。两份工程编辑互相独立。

![三重墙全境](景点/c01.png)

[王都鸟瞰](景点/c21.png) · [希干希纳俯视](景点/plan.png) · [斜向鸟瞰](景点/skyline.png) · [越墙长焦](景点/above.png)

## 画面与模型的范围

全境时间线有 28 个机位。前 26 个在城区版也能找到，27 和 28 是王宫前庭与王都街面。相册收录 28 幅对应画面及 5 幅单独取景，沿用第十一版已经交付的 14 张图，本次补齐 19 张。全城已有远景，近景集中在南市、河港、山丘和王宫周边。942 栋街屋中仅三家店完成可进入的底层内装。

原始细节和内嵌贴图保留给 F12。全境 31,429 株树按渲染相机距离切换细节。近处的阔叶树可共享山丘大树的枝叶、根和藤，松树、冷杉和巨树有各自造型。山丘大树有 204,288 片独立叶子。浏览网格是静态缓存，原件经手动修改后缓存不会自动重建。如需修改房屋排列，先保存副本并关闭分区浏览，在大纲中隐藏「仅供浏览」集合，启用相应原件的视口显示。正式渲染始终使用原件。

## 同机对比

在 GTX 1650、Blender 4.5.17 上，用 1280 × 720 实体视图离屏绘制相同的 13 个转动角度。每个地点去掉头 3 次，取其余 10 次同步绘制的中位数，表内单位为毫秒。数字越小，转动视角时等待越短。结果不包括打开文件、首次上传网格、切换分区或 F12 渲染的时间。机器、后台程序和视口尺寸会影响结果。

| 工程与地点 | 第十一版 | 第十二版分区浏览 |
| --- | ---: | ---: |
| 全境 · 三重墙 | 562.9 | 39.5 |
| 全境 · 王都与王宫 | 249.8 | 58.6 |
| 全境 · 王宫前庭 | 272.6 | 31.3 |
| 全境 · 王都街景 | 271.7 | 35.2 |
| 全境 · 南市主街 | 263.1 | 25.9 |
| 全境 · 山丘大树 | 267.4 | 55.4 |
| 城区 · 主街 | 195.5 | 30.9 |
| 城区 · 石桥 | 35.1 | 19.7 |

分区缓存会增加文件大小。全境约 382 MB，城区约 126 MB，单棵树约 40 MB。对街心树和王宫前庭做了 480 × 270、每像素 3 次采样的固定参数回归测试，两个版本的 RGB 像素一致。

## 设定与来源

本项目是个人静态三维建模练习，按 845 年场景制作，三位巨人同时摆放用于造型与比例展示。建筑位置、城内街区和王都布局含推定设计。没有官方三维模型或精确坐标。

[建模空间资料](docs/aot_845_modeling_reference.md)区分原作、衍生、画面推断和未知信息。原设参考半径约 250、380、480 公里。此版按个人方案使用 140、320、480 公里，西纳以城市为主，城门按西纳独角兽、罗塞和玛利亚双玫瑰布置。全境部分景物放大，城区使用米制。

- 造型参考 [巨人资料](https://www.attackontitan.nl/en/titans/)、[超大型巨人示意](https://shingekii.neocities.org/)、[铠之巨人介绍](https://kaiyodo.co.jp/items/revoltech/nr156/)及[山丘树画面](https://www.nownews.com/news/6296259)。
- 木材、灰泥和铺路石使用 Poly Haven 的 [Weathered Brown Planks](https://polyhaven.com/a/weathered_brown_planks)、[Rough Plaster Broken](https://polyhaven.com/a/rough_plaster_broken) 和 [Cobblestone Floor 08](https://polyhaven.com/a/cobblestone_floor_08)。天空由程序生成。
