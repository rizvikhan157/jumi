#!/usr/bin/env python3
"""Beast slice 46: make a temp template-absent GGUF copy for proof (b).

Copies SRC to DST (temp only, never tracked), then walks the GGUF v3
metadata KV section with a stdlib-only parser and renames the
chat_template KV key in place (same length: first byte of the
"chat_template" component becomes "X", e.g. "tokenizer.chat_template"
-> "tokenizer.Xhat_template"). Tensor bytes and every other KV are
untouched; llama then reports no chat template for the copy, which
is exactly the template-absent state the bridge fallback must handle.
Usage: strip_chat_template.py SRC_GGUF DST_GGUF
"""

import shutil
import struct
import sys

# GGUF metadata value types (gguf.h GGUF_TYPE_*).
FIXED = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def read_string(data, off):
    (n,) = struct.unpack_from("<Q", data, off)
    off += 8
    return data[off:off + n], off + n, off


def skip_value(data, off, vtype):
    if vtype in FIXED:
        return off + FIXED[vtype]
    if vtype == 8:  # STRING
        _, off, _ = read_string(data, off)
        return off
    if vtype == 9:  # ARRAY
        (etype,) = struct.unpack_from("<I", data, off)
        off += 4
        (count,) = struct.unpack_from("<Q", data, off)
        off += 8
        for _ in range(count):
            off = skip_value(data, off, etype)
        return off
    raise ValueError(f"unknown GGUF value type {vtype} at {off}")


def find_chat_template_key_offsets(data):
    if data[0:4] != b"GGUF":
        raise ValueError("not a GGUF file (bad magic)")
    (version,) = struct.unpack_from("<I", data, 4)
    if version != 3:
        raise ValueError(f"expected GGUF version 3, got {version}")
    (kv_count,) = struct.unpack_from("<Q", data, 16)
    off = 24
    hits = []
    for _ in range(kv_count):
        key, off, key_start = read_string(data, off)
        (vtype,) = struct.unpack_from("<I", data, off)
        off += 4
        off = skip_value(data, off, vtype)
        text = key.decode("utf-8", "replace")
        if text == "chat_template" or text.endswith(".chat_template"):
            comp = text.rindex("chat_template")
            hits.append(key_start + comp)
    return hits


def main(argv):
    if len(argv) != 3:
        print("usage: strip_chat_template.py SRC_GGUF DST_GGUF", file=sys.stderr)
        return 2
    src, dst = argv[1], argv[2]
    with open(src, "rb") as fh:
        head = fh.read(8 * 1024 * 1024)
    hits = find_chat_template_key_offsets(head)
    if not hits:
        print(f"STRIP_FAIL no chat_template KV found in {src}", file=sys.stderr)
        return 1
    shutil.copyfile(src, dst)
    with open(dst, "r+b") as fh:
        for hit in hits:
            fh.seek(hit)
            assert fh.read(1) == b"c", hits
            fh.seek(hit)
            fh.write(b"X")
    print(f"STRIPPED keys={len(hits)} src={src} dst={dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
