"""离线拍摄与视口工具共同使用同一套雾化距离。"""

STREET_RANGE = (12, 295)
AERIAL_RANGE = (353, 251)


def frame(scene, key):
    """依机位切换深度雾。白模不调用，晨昏场景缺少节点时直接报错。"""
    mist = scene.world.mist_settings
    mist.start, mist.depth = AERIAL_RANGE if key == "G6" else STREET_RANGE
    depth = scene.node_tree.nodes["DepthFade"]
    depth.inputs[1].default_value = mist.start
    depth.inputs[2].default_value = mist.start + mist.depth
