# Attack on Titan 3D Modeling

**第十一版 · 希干希纳与三重城墙**

[下载完整工程 ZIP · 326 MB](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v11/attack-on-titan-v11.zip)　·　[查看版本说明](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/tag/v11)

![希干希纳全城与南郊](previews/v11-skyline.png)

[全城俯视图 · 3200 × 1800](previews/v11-plan.png)　·　[斜向鸟瞰 · 2368 × 1332](previews/v11-skyline.png)

北面主墙与南面的半圆城墙围出希干希纳。沿主街可以往返南北门，东侧运河上有四座石桥。整座城区已渲染远景，近景细化集中在主街、河港和山丘。两张鸟瞰图在整包上传后补充，单独放在仓库的 previews 目录。

## 换一台电脑打开

1. 安装 [Blender 4.5 LTS](https://www.blender.org/download/lts/4-5/)。项目在 Blender 4.5.17 LTS 验证，渲染默认走 CPU。
2. 在 [公开下载页](https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/tag/v11) 选 **attack-on-titan-v11.zip**，完整解压。项目主页的 Source code 压缩包可能只含大文件指针。
3. 第一次先打开 **models/shiganshina-walk-v11.blend**。打开即在南门外，按 **F12** 渲染完整材质及光照。需要看全图时再打开 **models/attack-on-titan-world-v11.blend**。为减少占用，建议一次只开一份。

| 工程 | 范围 | 顶部标签 |
| --- | --- | --- |
| [希干希纳精细版](models/shiganshina-walk-v11.blend) · 约 118 MB | 用米计量，942 栋街屋、4 座桥、2 道门、6 个普通巨人及 3 个展示角色 | 01 三位巨人、02 山丘、03 主街、04 面包房、05 树下、06 铠之巨人、07 酒馆、08 石桥、09 书店、10 屋顶、11 女巨人 |
| [三重城墙全境](models/attack-on-titan-world-v11.blend) · 约 192 MB | 三道城墙、12 个突出区、王都、林地、15 个普通巨人及 3 个展示角色 | 01 三位巨人、02 全境、03 王都、04 地下街、05 山丘、06 王宫前庭、07 西纳住宅、08 从墙上看、09 王都街景、10 南市、11 西纳全景 |

两份都是可编辑的独立工程，各自内嵌 10 张纹理。默认显示简化光照，移动更方便。开在其中一份的修改不会自动同步到另一份。若用 Git 获取，请先安装 Git LFS。

```shell
git lfs install
git clone https://github.com/chasen2041maker/attack-on-titan-3d-modeling.git
cd attack-on-titan-3d-modeling
git lfs pull
git lfs fsck
```

## 在城区走动

**Windows 快捷入口**　双击根目录的 **Start-City.cmd**。如果找不到 Blender，把 blender.exe 拖到出现的窗口中回车。这个入口只为当前会话加载 [漫游工具](scripts/visit.py)，不会改 Blender 全局设置。

- 点三维视图上方的 **选机位**，选 **09 南市**。按 **F6** 后移动鼠标转头，W、A、S、D 控制前后左右，按住 Shift 加速。按 Esc 或 F6 结束步行。
- 想看当前视角的高清效果，结束移动后点 **此处取景**，再按 **F12**。这会在时间线末尾建立或更新一台个人相机，保留原有展示机位。
- 步行支持主街、石桥和三家店的通道。碰撞使用简化几何，少数道具和树枝仍可能穿过。没有走到房屋内部的入口时，建筑只展示外观。

**直接打开 .blend**　不用插件也能查看和编辑。鼠标放在三维画面里，按 Shift 与数字 1 左边的键，进入 Blender 原生导航。WASD 移动，Q 降低，E 升高，左键确认，Esc 取消。顶部标签用于切换视口，F12 使用时间线所选相机。

整包内的说明记录了最初的私有仓库状态。仓库现已公开，下载无需登录。

## 看高清画面

![从南门看三位巨人](previews/v11-101.png)

将时间线当前帧设为下列数字，再按 **F12**。这些数字用于选择独立静帧机位。右上角集合 **28** 管理三位特殊巨人和蒸汽。关闭整个集合的视口及渲染可见性即可只保留无名巨人。

| 时间线位置 | 画面 |
| --- | --- |
| 1 至 5 | 三位同框、超大型巨人、铠之巨人、女巨人、[南门与身高对照](previews/v11-105.png) |
| 6 至 10 | [坡顶](previews/v11-97.png)、[城墙与老树](previews/v11-93.png)、[树下](previews/v11-94.png)、[主街](previews/v11-71.png)、[街心树](previews/v11-99.png) |
| 11 至 14 | 面包房、酒馆、书店、[无名巨人](previews/v11-110.png) |
| 15 至 17 | [超大型巨人](previews/v11-106.png)、[铠之巨人](previews/v11-108.png)、[女巨人](previews/v11-109.png)的面部细节 |
| 18 至 26 | 全景、墙顶、石桥、树梢、城墙、无名巨人特写、仰视、屋顶、外门 |
| 27 和 28 | 仅全境工程有这两个预设，分别看宫苑与王都街景 |

![从墙内望向超大型巨人](previews/v11-above.png)

上图是另取的长焦静帧。相机在米制场景的 (57.6, −84, 49.45)，朝向 (0.92, −276, 52.41)，镜头 302 mm，天空取样角度单独调整。

## 山丘与树

![树下的野花与天空](previews/v11-97.png)

山丘大树有 204,288 片独立叶子，用树根、侧枝、藤叶、树皮裂纹和透光材质表现近景。全境有 31,429 棵树按活动相机距离选择细节。靠近的阔叶树复用这棵树的网格，松木、冷杉和长干巨树保留各自形态。远处使用简化树，避免给每一株都复制整套网格。只移动自由视口时，近景树仍以渲染相机为准。可在快捷入口中点 **此处取景** 更新。

| 调整前 | 第十一版 |
| --- | --- |
| ![旧版树](previews/v11-before.png) | ![新版树](previews/v11-93.png) |

## 还原范围与参考

这是个人静态三维建模练习。以 845 年为基础，三位巨人同框用于身高和造型展示，未按同一段剧情摆放。几何、发型、表情和铠甲按可见特征自行重建，无官方模型或精确坐标。城内只做了三间可进入的底层店铺。其他突出区和王都仍有远景建筑。

- [建模空间资料](docs/aot_845_modeling_reference.md)保留原作、衍生、画面推断及未知标记。原参考半径约 250、380、480 公里，本版采用个人选定的 140、320、480 公里。西纳以城市为主。全境局部景物有放大处理，希干希纳精细版使用米制。城门按个人方案配徽章，西纳独角兽，罗塞和玛利亚双玫瑰。
- 角色高度参照[巨人资料表](https://www.attackontitan.nl/en/titans/)，超大型 60 米、铠之 15 米、女巨人 14 米。造型参考[超大型巨人示意](https://shingekii.neocities.org/)、[海洋堂女型巨人介绍](https://kaiyodo.co.jp/items/revoltech/nr156/)和[山丘树画面](https://www.nownews.com/news/6296259)。
- 木材、灰泥和铺路石纹理来自 Poly Haven 的 [Weathered Brown Planks](https://polyhaven.com/a/weathered_brown_planks)、[Rough Plaster Broken](https://polyhaven.com/a/rough_plaster_broken) 和 [Cobblestone Floor 08](https://polyhaven.com/a/cobblestone_floor_08)。天空由程序生成。
