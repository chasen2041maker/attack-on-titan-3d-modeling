"""样板街区入口。纯 Python 布局和测量以本地米制为准。"""

from aotgen.layout.plots import generate


def plan(spec, seed):
    """按已验证的 M2 路网返回有序的地块清单，若无法满足占地约束则报错。"""
    return generate(spec, seed)


def features(spec, seed, lod):
    """按选择的细节级别生成道路、广场和市场。每项返回编号、世界网格和阻挡轮廓。"""
    from aotgen.layout.streets import roads
    from aotgen.layout.market import market

    yield from roads(spec, seed, lod)
    yield from market(spec, seed, lod)
