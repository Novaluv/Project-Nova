"""Read Script.Source columns from Roblox binary places without modifying them.

The chunk format follows https://dom.rojo.space/binary . Zstandard-compressed
chunks require the optional zstandard package. Other compressed chunks use
raw LZ4 blocks.
"""
from pathlib import Path
import struct

SCRIPT_CLASSES = {"Script", "LocalScript", "ModuleScript"}
MAGIC = b"<roblox!\x89\xff\r\n\x1a\n"
MAX_CHUNK = 256 * 1024 * 1024


def lz4_block(data, expected):
    out = bytearray()
    pos = 0
    def length(base):
        nonlocal pos
        if base == 15:
            while True:
                if pos >= len(data):
                    raise ValueError("Truncated LZ4 length.")
                part = data[pos]
                pos += 1
                base += part
                if part != 255:
                    break
        return base
    while pos < len(data):
        token = data[pos]
        pos += 1
        literals = length(token >> 4)
        if pos + literals > len(data) or len(out) + literals > expected:
            raise ValueError("Invalid LZ4 literals.")
        out.extend(data[pos:pos + literals])
        pos += literals
        if pos == len(data):
            break
        if pos + 2 > len(data):
            raise ValueError("Truncated LZ4 offset.")
        offset = data[pos] | (data[pos + 1] << 8)
        pos += 2
        count = length(token & 15) + 4
        if not offset or offset > len(out) or len(out) + count > expected:
            raise ValueError("Invalid LZ4 match.")
        block = bytes(out[-offset:])
        out.extend((block * ((count + offset - 1) // offset))[:count])
    if len(out) != expected:
        raise ValueError("LZ4 size mismatch.")
    return bytes(out)


class Cursor:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, count):
        if count < 0 or self.pos + count > len(self.data):
            raise ValueError("Truncated Roblox chunk.")
        result = self.data[self.pos:self.pos + count]
        self.pos += count
        return result

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def string(self):
        return self.take(self.u32())


def binary_scripts(path):
    classes = {}
    with Path(path).open("rb") as stream:
        header = stream.read(32)
        if len(header) != 32 or not header.startswith(MAGIC):
            raise ValueError("Not a Roblox binary place.")
        while True:
            raw = stream.read(16)
            if len(raw) != 16:
                raise ValueError("Truncated Roblox chunk header.")
            kind, compressed, size, reserved = struct.unpack("<4sIII", raw)
            if size > MAX_CHUNK or compressed > MAX_CHUNK:
                raise ValueError("Roblox chunk exceeds the extraction limit.")
            body = stream.read(compressed or size)
            if len(body) != (compressed or size):
                raise ValueError("Truncated Roblox chunk body.")
            if kind == b"END\x00":
                break
            if kind not in (b"INST", b"PROP"):
                continue
            if compressed:
                if body.startswith(b"\x28\xb5\x2f\xfd"):
                    try:
                        import zstandard
                    except ImportError as exc:
                        raise RuntimeError("Install zstandard to read this place.") from exc
                    body = zstandard.ZstdDecompressor().decompress(body, max_output_size=size)
                    if len(body) != size:
                        raise ValueError("Zstandard size mismatch.")
                else:
                    body = lz4_block(body, size)
            cursor = Cursor(body)
            if kind == b"INST":
                class_id = cursor.u32()
                name = cursor.string().decode("utf-8", "replace")
                cursor.take(1)  # Object format, including services
                classes[class_id] = (name, cursor.u32())
            else:
                class_id = cursor.u32()
                prop = cursor.string()
                if prop != b"Source" or class_id not in classes:
                    continue
                name, count = classes[class_id]
                if name not in SCRIPT_CLASSES or cursor.take(1) != b"\x01":
                    continue
                for index in range(count):
                    value = cursor.string().decode("utf-8", "replace")
                    if value.strip():
                        yield f"{name} #{index + 1}", value
