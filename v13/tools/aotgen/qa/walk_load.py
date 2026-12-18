"""单独进程的 M2 打开测量。计时从启动 Blender 前开始，前台包含首次同步窗口重绘。"""

import ctypes
import json
from pathlib import Path
import sys
import time

import bpy


TARGET, START_NS = sys.argv[sys.argv.index("--") + 1 :]
FILE_READY_NS = time.perf_counter_ns()


class MemoryCounters(ctypes.Structure):
    """Windows PROCESS_MEMORY_COUNTERS。工作集峰值单位为字节。"""

    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("PageFaultCount", ctypes.c_uint32),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _peak_rss():
    if sys.platform != "win32":
        import resource

        scale = 1 if sys.platform == "darwin" else 1024
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale
    current = ctypes.WinDLL("kernel32").GetCurrentProcess
    current.restype = ctypes.c_void_p
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    read = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    read.argtypes = (ctypes.c_void_p, ctypes.POINTER(MemoryCounters), ctypes.c_uint32)
    read.restype = ctypes.c_int
    if not read(current(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.PeakWorkingSetSize


def _elapsed(now):
    return round((now - int(START_NS)) * 1e-9, 6)


def _measure():
    if bpy.app.version != (4, 5, 17):
        raise RuntimeError("M2 要求 Blender 4.5.17 LTS")
    scene = bpy.context.scene
    if (
        not bpy.data.filepath
        or not scene.camera
        or any(lib.is_missing for lib in bpy.data.libraries)
    ):
        raise ValueError("主场景、机位或外链资产缺失")
    bpy.context.view_layer.update()
    if not bpy.app.background:
        state = bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        if state != {"FINISHED"}:
            raise RuntimeError(f"窗口重绘失败 {state}")
    ready = _elapsed(time.perf_counter_ns())
    peak = _peak_rss()
    images = [
        image for image in bpy.data.images if image.source == "FILE" and image.users
    ]
    result = dict(
        mode="background" if bpy.app.background else "foreground",
        file_s=_elapsed(FILE_READY_NS),
        ready_s=ready,
        peak_rss_bytes=peak,
        blender=bpy.app.version_string,
        blend_bytes=Path(bpy.data.filepath).stat().st_size,
        object_count=len(scene.objects),
        library_count=len(bpy.data.libraries),
        texture_count=len(images),
        texture_bytes=sum(
            img.size[0] * img.size[1] * img.channels * (4 if img.is_float else 1)
            for img in images
        ),
    )
    Path(TARGET).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print("M2_LOAD", result, flush=True)


def _foreground():
    try:
        _measure()
    finally:
        bpy.ops.wm.quit_blender()


if __name__ == "__main__":
    if bpy.app.background:
        _measure()
    else:
        bpy.app.timers.register(_foreground, first_interval=0.05)
