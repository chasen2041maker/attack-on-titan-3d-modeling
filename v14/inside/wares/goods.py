"""按用途调度桌面尺寸的成品和手工具，各自保留独立网格。"""


def build(m, kind, i):
    """在空网格内制作第 i 款器物，未知用途抛 KeyError。"""
    from . import pantry, needles, pottery, books, finery, workshop, freight

    for section in (pantry, needles, pottery, books, finery, workshop, freight):
        if kind in section.BUILDERS:
            section.BUILDERS[kind](m, i)
            return
    raise KeyError(kind)
