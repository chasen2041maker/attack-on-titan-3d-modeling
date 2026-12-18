"""检查出图文件并移除包含路径的附加信息，标准 Python 与 Blender 共用。"""

import hashlib
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
META = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}


def digest(path):
    """计算本地文件的 SHA-256，读取失败直接抛错。"""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _chunks(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("非法 PNG")
    index = len(SIGNATURE)
    while len(data) - index >= 12:
        size, tag = struct.unpack_from(">I4s", data, index)
        end = index + size + 8
        if (
            end + 4 > len(data)
            or zlib.crc32(data[index + 4 : end])
            != struct.unpack_from(">I", data, end)[0]
        ):
            raise ValueError("PNG 校验不符")
        yield tag, data[index : end + 4]
        index = end + 4
        if tag == b"IEND":
            if index != len(data) or size != 0:
                raise ValueError("PNG 结束块不完整")
            return
    raise ValueError("PNG 缺少结束块")


def sanitized(data, *, resolution=None, camera=None):
    """保留 IDAT 原压缩字节，仅移除元数据。可逐一检查 Blender 写入的分辨率和实际相机名。"""
    result = bytearray(SIGNATURE)
    pixels = False
    camera_bytes = None
    dimensions = None
    for tag, chunk in _chunks(data):
        if tag == b"IHDR" and len(chunk) == 25:
            dimensions = list(struct.unpack_from(">II", chunk, 8))
        if tag == b"IDAT":
            pixels = True
        if tag == b"tEXt" and chunk[8:-4].startswith(b"Camera\0"):
            camera_bytes = chunk[15:-4]
        if tag not in META:
            result.extend(chunk)
    if (
        not dimensions
        or not pixels
        or (resolution is not None and resolution != dimensions)
    ):
        raise ValueError("PNG 分辨率或像素数据不符")
    if camera is not None and camera.encode("utf8") != camera_bytes:
        raise ValueError("实际渲染机位与记录不一致")
    return bytes(result)
