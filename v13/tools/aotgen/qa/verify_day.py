"""在 Blender 后台重开两份 M3 工程，核实同种子构建与解压后的外链。"""

from hashlib import sha256
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

SCALAR_TOLERANCE = 1e-5
ANGLE_TOLERANCE_DEG = 0.0001
CLOUD_TARGET_M = (60, 60, 125)
CLOUD_TOLERANCE_M = 0.002
START_CAMERA = "G1"


def _check(label, actual, expected, tolerance=SCALAR_TOLERANCE):
    if isinstance(expected, (tuple, list)):
        for i, (a, b) in enumerate(zip(actual, expected, strict=True)):
            _check(f"{label}[{i}]", a, b, tolerance)
        return
    if type(expected) in (float, int):
        valid = math.isclose(actual, expected, abs_tol=tolerance)
    else:
        valid = actual == expected
    if not valid:
        raise ValueError(f"{label} 实测 {actual}，预期 {expected}")


def _graph(tree, wires, values):
    # 反查实际输入，排除预设节点虽存在却被断开、静音或外部信号覆盖的情况。
    for name, index, source, output in wires:
        node = tree.nodes[name]
        links = node.inputs[index].links
        label = f"{tree.name}/{name}[{index}]"
        if len(links) != 1 or node.mute or links[0].is_muted or links[0].from_node.mute:
            raise ValueError("无效连接 " + label)
        _check(label, links[0].from_node.name, source)
        _check(label, links[0].from_socket.name, output)
    for name, index, expected in values:
        socket = tree.nodes[name].inputs[index]
        if socket.is_linked:
            raise ValueError(f"{name}[{index}] 有外部输入")
        _check(f"{name}[{index}]", socket.default_value, expected)


def _texture(node, base, filename):
    image = node.image
    if not image or not image.filepath.startswith("//"):
        raise ValueError("环境图像缺失或未使用相对路径 " + filename)
    path = Path(bpy.path.abspath(image.filepath, library=image.library))
    _check(node.name, path.resolve(strict=True), base / "textures" / filename)


def _verify_sun(sc, expected):
    sun = sc.objects["DaySun"]
    _check("太阳光源类型", sun.data.type, "SUN")
    _check("太阳参与渲染", sun.hide_render, False)
    _check("太阳投影", sun.data.use_shadow, True)
    _check("太阳能量", sun.data.energy, expected["energy"])
    _check("太阳颜色", sun.data.color, expected["sunlight"])
    # 灯光沿自身 -Z 发射，世界矩阵第三列 +Z 为地面指向太阳的方向。
    ray = sun.matrix_world.to_3x3().col[2].normalized()
    altitude = math.degrees(math.atan2(ray.z, math.hypot(ray.x, ray.y)))
    azimuth = math.degrees(math.atan2(ray.x, -ray.y))
    _check("太阳高度", altitude, expected["altitude"], ANGLE_TOLERANCE_DEG)
    _check("正南起算太阳方位", azimuth, expected["azimuth"], ANGLE_TOLERANCE_DEG)
    _check("太阳高度标记", sc["sun_altitude_deg"], expected["altitude"])
    _check("太阳方位标记", sc["sun_azimuth_deg"], expected["azimuth"])
    print("M3_SUN", sc["aot_light"], round(altitude, 4), round(azimuth, 4))
    return ray


def _verify_sky(base, sc, expected):
    _check("环境节点启用", sc.world.use_nodes, True)
    tree = sc.world.node_tree
    _texture(tree.nodes["Kloofendal"], base, "T_Sky.hdr")
    _check("世界输出", tree.nodes["Output"].is_active_output, True)
    _graph(
        tree,
        [
            ("Rotation", 0, "Direction", "Generated"),
            ("Kloofendal", 0, "Rotation", "Vector"),
            ("Shoulder", 0, "Kloofendal", "Color"),
            ("Tint", 0, "Shoulder", "Vector"),
            ("Altitude", 0, "Direction", "Generated"),
            ("Horizon", 0, "Altitude", "Z"),
            ("HorizonColour", 0, "Horizon", "Result"),
            ("HorizonColour", 2, "Tint", "Vector"),
            ("LowerHemisphere", 0, "Altitude", "Z"),
            ("BelowHorizon", 0, "LowerHemisphere", "Result"),
            ("BelowHorizon", 2, "HorizonColour", "Color"),
            ("Light", 0, "BelowHorizon", "Color"),
            ("Output", 0, "Light", "Background"),
        ],
        [
            ("Rotation", "Rotation", (0, 0, expected["rotation"])),
            ("Tint", 1, expected["sky"]),
            ("HorizonColour", 1, expected["horizon"]),
            ("Light", "Strength", expected["skylight"]),
        ],
    )


def _verify_clouds(base, sc, expected, ray):
    flag = sc.objects["CloudFlag"]
    _check("云影参与渲染", flag.hide_render, False)
    _check("云影投射", flag.visible_shadow, True)
    _check("相机直视云影片", flag.visible_camera, False)
    _check("云影相机剔除", flag.cycles.use_camera_cull, False)
    _check("云影 UV", flag.data.uv_layers.active.name, "UV0")
    pos = flag.matrix_world.translation
    hit = pos - ray * (pos.z / ray.z)
    _check(
        "投影中心与滤光片高度", (hit.x, hit.y, pos.z), CLOUD_TARGET_M, CLOUD_TOLERANCE_M
    )
    mat = flag.active_material
    _check("云影材质节点", mat.use_nodes, True)
    tree = mat.node_tree
    _texture(tree.nodes["CloudField"], base, "T_WeatherMask.png")
    _check("云影输出", tree.nodes["Output"].is_active_output, True)
    _graph(
        tree,
        [
            ("BakedCloud", 0, "CloudField", "Color"),
            ("Transmittance", 0, "BakedCloud", "Green"),
            ("Shadow", "Color", "Transmittance", "Result"),
            ("Output", 0, "Shadow", "BSDF"),
        ],
        [("Transmittance", 3, expected["shadow"]), ("Transmittance", 4, 1)],
    )


def _verify_fog(sc, expected):
    from aotgen.walk.haze import STREET_RANGE

    _check("合成器启用", sc.use_nodes and sc.render.use_compositing, True)
    layer = sc.view_layers[0]
    _check("深度和位置通道", layer.use_pass_z and layer.use_pass_position, True)
    _check("前景透光阈值", layer.pass_alpha_threshold, 0)
    mist = sc.world.mist_settings
    _check("街景雾距", (mist.start, mist.depth), STREET_RANGE)
    tree = sc.node_tree
    for name in ("Fade", "OpticalPath", "Air"):
        _check(name, tree.nodes[name].operation, "MULTIPLY")
    _check("远景裁剪", tree.nodes["Finite"].operation, "LESS_THAN")
    for name in ("HeightFog", "DepthFade"):
        _check(name + " 限幅", tree.nodes[name].use_clamp, True)
    _graph(
        tree,
        [
            ("WorldHeight", 0, "Scene", "Position"),
            ("HeightFog", 0, "WorldHeight", "Z"),
            ("DepthFade", 0, "Scene", "Depth"),
            ("Finite", 0, "Scene", "Depth"),
            ("Fade", 0, "Finite", "Value"),
            ("Fade", 1, "DepthFade", "Value"),
            ("OpticalPath", 0, "HeightFog", "Value"),
            ("OpticalPath", 1, "Fade", "Value"),
            ("Air", 0, "OpticalPath", "Value"),
            ("Atmosphere", 0, "Air", "Value"),
            ("Atmosphere", 1, "Scene", "Image"),
            ("Courtyard", 0, "Atmosphere", "Image"),
            ("SoftLight", 0, "Courtyard", "Image"),
            ("Falloff", 1, "SoftLight", "Image"),
            ("Grain", 1, "Falloff", "Image"),
            ("Image", 0, "Grain", "Image"),
        ],
        [
            ("DepthFade", 1, mist.start),
            ("DepthFade", 2, mist.start + mist.depth),
            ("HeightFog", 1, 0),
            ("HeightFog", 2, 58),
            ("HeightFog", 3, 1),
            ("HeightFog", 4, 0.56),
            ("Finite", 1, 1950),
            ("Air", 1, expected["air"]),
            ("Atmosphere", 2, expected["haze"]),
        ],
    )


def _verify_capture(sc, spec, seed):
    _check("初始机位", sc.camera.name, START_CAMERA)
    for shot in spec["golden"]["golden"]:
        key = shot["id"]
        cam = sc.objects[key].data
        for field in ("type", "sensor_fit", "shift_x", "shift_y"):
            _check(f"{key}/{field}", getattr(cam, field), shot[field])
        for field in (
            "lens_mm",
            "sensor_width_mm",
            "sensor_height_mm",
            "clip_start_m",
            "clip_end_m",
        ):
            _check(f"{key}/{field}", getattr(cam, field.rsplit("_", 1)[0]), shot[field])
        for field, value in shot["dof"].items():
            prop = (
                "use_dof"
                if field == "enabled"
                else field.removesuffix("_rad").removesuffix("_m")
            )
            _check(f"{key}/{prop}", getattr(cam.dof, prop), value)
    render = sc.render
    budget = spec["budgets"]["offline"]
    _check("渲染器", render.engine, budget["engine"])
    _check("工程设备", sc.cycles.device, "CPU" if budget["device"] == "CPU" else "GPU")
    _check(
        "渲染尺寸", (render.resolution_x, render.resolution_y), budget["resolution_px"]
    )
    _check("输出比例", render.resolution_percentage, 100)
    _check("原片格式", render.image_settings.file_format, "PNG")
    _check("原片色彩", render.image_settings.color_mode, "RGB")
    _check("透明天幕", render.film_transparent, False)
    _check("持续数据", render.use_persistent_data, budget["persistent_data"])
    _check("种子", sc.cycles.seed, seed)
    _check("采样上限", sc.cycles.samples, budget["samples_max"])
    _check("自适应采样", sc.cycles.use_adaptive_sampling, budget["adaptive"])
    _check("噪声阈值", sc.cycles.adaptive_threshold, 0.018)
    _check("间接反弹", sc.cycles.diffuse_bounces in budget["diffuse_bounces"], True)
    _check("光泽反弹", sc.cycles.glossy_bounces, budget["glossy_bounces"])
    _check(
        "相机剔除",
        render.use_simplify and sc.cycles.use_camera_cull,
        budget["camera_cull"],
    )
    _check("反射焦散", sc.cycles.caustics_reflective, budget["caustics"])
    _check("折射焦散", sc.cycles.caustics_refractive, budget["caustics"])
    _check("降噪启用", sc.cycles.use_denoising, True)
    _check("降噪器", sc.cycles.denoiser, "OPENIMAGEDENOISE")
    _check("色彩变换", sc.view_settings.view_transform, "AgX")
    _check("调色", sc.view_settings.look, "AgX - Medium High Contrast")
    _check("曝光", sc.view_settings.exposure, 0.13)


def _verify_libraries(base):
    for lib in bpy.data.libraries:
        path = Path(bpy.path.abspath(lib.filepath)).resolve(strict=True)
        if lib.is_missing or not path.is_relative_to(base):
            raise ValueError(f"缺失或外部的库 {lib.name}")
    print("M3_LIBRARIES", len(bpy.data.libraries))


def open_checked(base, name, preset, manifest, spec):
    """重开指定样板并校验光照、镜头、渲染设置和库路径。校验不符即报错。"""
    from aotgen.lighting import daylight

    bpy.ops.wm.open_mainfile(
        filepath=str(base / name), load_ui=False, use_scripts=False
    )
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    expected = daylight.PRESETS[preset]
    if sc["aot_light"] != preset or sc["local_time"] != expected["clock"]:
        raise ValueError("预设标记错误 " + name)
    # 先核实磁盘中的预设，随后才能切回晨间做跨时段一致性比对。
    ray = _verify_sun(sc, expected)
    _verify_sky(base, sc, expected)
    _verify_clouds(base, sc, expected, ray)
    _verify_fog(sc, expected)
    _verify_capture(sc, spec, manifest["seed"])
    _verify_libraries(base)
    return sc


def _verify_scene(base, name, preset, manifest, spec):
    from aotgen.lighting import daylight
    from aotgen.qa.street_check import audit

    open_checked(base, name, preset, manifest, spec)
    result = audit(base)
    if preset == "evening":
        if result["transforms_sha256"] == manifest["transforms_sha256"]:
            raise ValueError("太阳与云影变换没有更新")
        daylight.change(base, "morning")
        result = audit(base)
    if result != manifest:
        keys = sorted(
            k
            for k in result.keys() | manifest.keys()
            if result.get(k) != manifest.get(k)
        )
        raise ValueError(f"{name} 重开后清单差异 {keys}")
    print("M3_SCENE", name, len(result["maps"]), len(result["textures"]))


def verify(base, reference):
    """比较两个独立目录。只读回装主包，重新测量网格，任一不一致即抛错。"""
    from aotgen.core.daycycle import MODEL, EVENING_MODEL
    from aotgen.core.district import _read
    from aotgen.qa.verify_block import _walk

    if bpy.app.version != (4, 5, 17) or not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("需从 Blender 4.5.17 后台空场景启动")
    if base.samefile(reference) or any(
        "第十二版" in p.parts for p in (base, reference)
    ):
        raise ValueError("需要两个独立的 M3 输出目录")
    files = (
        "build_manifest.json",
        "spec.json",
        "navigation.json",
        "lots.json",
        "v13/assets/cells.json",
    )
    for file in files:
        if (base / file).read_bytes() != (reference / file).read_bytes():
            raise ValueError("构建差异 " + file)
    path = base / files[0]
    manifest = _read(path)
    spec = _read(base / "spec.json")
    _verify_scene(base, EVENING_MODEL, "evening", manifest, spec)
    _verify_scene(base, MODEL, "morning", manifest, spec)
    # 随包脚本从交付目录导入。只读复核时不在其中生成字节码缓存。
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        _walk(base, "M3")
    finally:
        sys.dont_write_bytecode = previous
    print("M3_MATCH", sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    verify(
        *(Path(p).resolve(strict=True) for p in sys.argv[sys.argv.index("--") + 1 :])
    )
