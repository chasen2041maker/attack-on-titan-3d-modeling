"""整理本次静态 FBX 的局部 ID，并从最终二进制中独立核对单位和 LOD 拓扑。"""

from io_scene_fbx import parse_fbx, encode_bin
import numpy as np

CM_PER_M = 100
DISTANCE_TOLERANCE_M = 0.00002
FBX_VERSION = 7400
PROPERTY_WRITERS = dict(
    zip(
        b"BCZYILFDRSilfdbc",
        (
            "bool",
            "char",
            "int8",
            "int16",
            "int32",
            "int64",
            "float32",
            "float64",
            "bytes",
            "string",
            "int32_array",
            "int64_array",
            "float32_array",
            "float64_array",
            "bool_array",
            "byte_array",
        ),
        strict=True,
    )
)
STAMP = {
    b"Version": 1000,
    b"Year": 1970,
    b"Month": 1,
    b"Day": 1,
    b"Hour": 10,
    b"Minute": 0,
    b"Second": 0,
    b"Millisecond": 0,
}


def _child(node, name):
    matches = [n for n in node.elems if n.id == name]
    if len(matches) != 1:
        raise ValueError(f"FBX 中 {name!r} 有 {len(matches)} 项")
    return matches[0]


def _document(path):
    root, version = parse_fbx.parse(str(path))
    if version != FBX_VERSION:
        raise ValueError(f"FBX 版本异常 {version}")
    return root


def _write_node(node):
    # 仅复用 Blender 随附的属性类型与编码器，不按字节替换文件内容。
    output = encode_bin.FBXElem(node.id)
    for code, value in zip(node.props_type, node.props, strict=True):
        getattr(output, "add_" + PROPERTY_WRITERS[code])(value)
    output.elems.extend(_write_node(n) for n in node.elems)
    return output


def normalize(path):
    """消除 Blender 在静态文件中写入的进程随机 ID 和时间戳。仅适用于本模块生成的三档样品。"""
    root = _document(path)
    stamp = _child(_child(root, b"FBXHeaderExtension"), b"CreationTimeStamp")
    for entry in stamp.elems:
        entry.props[0] = STAMP[entry.id]
    objects = _child(root, b"Objects").elems
    if any(
        n.id not in {b"Model", b"NodeAttribute", b"Geometry", b"Material"}
        for n in objects
    ):
        raise ValueError("导出数据中含有未登记的 FBX 对象类型")
    references = {0: 0}
    for i, node in enumerate(
        [_child(_child(root, b"Documents"), b"Document"), *objects], 1
    ):
        old = node.props[0]
        if old in references:
            raise ValueError("FBX ID 重复")
        references[old] = i
        node.props[0] = i
    names = {
        n.props[0]: n.props[1].split(b"\0", 1)[0] for n in objects if n.id == b"Model"
    }
    geometry = {n.props[0]: n for n in objects if n.id == b"Geometry"}
    for link in _child(root, b"Connections").elems:
        if link.props[0] != b"OO":
            raise ValueError("仅支持静态物体连接")
        a, b = (references[key] for key in link.props[1:3])
        link.props[1:3] = [a, b]
        if a in geometry:
            geometry[a].props[1] = names[b] + b"\0\x01Geometry"
    encode_bin.write(str(path), _write_node(root), FBX_VERSION)


def _name(node):
    return node.props[1].split(b"\0", 1)[0].decode("ascii")


def _units(root):
    settings = _child(_child(root, b"GlobalSettings"), b"Properties70")
    props = {p.props[0]: p.props[-1] for p in settings.elems}
    if (
        props[b"UnitScaleFactor"] != 1
        or props[b"UpAxis"] != 2
        or props[b"UpAxisSign"] != 1
    ):
        raise ValueError("FBX 需要厘米制且 +Z 向上")


def _geometry(node, source):
    raw = np.asarray(_child(node, b"Vertices").props[0], dtype="d").reshape(-1, 3)
    expected = np.asarray(source.verts, dtype="d")
    if raw.shape != expected.shape or not np.isfinite(raw).all():
        raise ValueError("FBX 顶点数量或坐标错误")
    distance = np.abs(raw / CM_PER_M - expected)
    if distance.max() > DISTANCE_TOLERANCE_M:
        raise ValueError(f"FBX 厘米坐标误差超标 {distance.max()} m")
    return float(distance.max() * CM_PER_M)


def check_file(path, sample, record):
    """核对 FBX 二进制层级、LOD 实际顺序、碰撞体独立性及全部顶点的厘米转换。"""
    root = _document(path)
    _units(root)
    objects = _child(root, b"Objects").elems
    names = {n.props[0]: _name(n) for n in objects if n.id == b"Model"}
    group = next(i for i, name in names.items() if name == sample.asset)
    attr = next(
        n for n in objects if n.id == b"NodeAttribute" and n.props[2] == b"LodGroup"
    )
    pairs = [tuple(n.props[1:3]) for n in _child(root, b"Connections").elems]
    meshes = [names[a] for a, b in pairs if b == group and a in names]
    if (attr.props[0], group) not in pairs or meshes != [
        lod["name"] for lod in record["lods"]
    ]:
        raise ValueError("LodGroup 名称、子节点顺序或属性连接不符")
    if sorted(names[a] for a, b in pairs if b == 0 and a != group) != sorted(
        c["name"] for c in record["collisions"]
    ):
        raise ValueError("UCX 必须处于根级")
    geometry = {_name(n): n for n in objects if n.id == b"Geometry"}
    ordered = [*meshes, *(c["name"] for c in record["collisions"])]
    models = [*sample.models, *sample.hulls]
    return max(
        _geometry(geometry[name], m) for name, m in zip(ordered, models, strict=True)
    )
