"""Convert .emb, .pes, .dsb (and test .dgt) files from Desktop\\2026 and 3-karko\\files into .dst.

Converted files are placed:
- Next to the source file inside C:\\Users\\djall\\Desktop\\2026 (if not already present)
- Into C:\\Users\\djall\\Desktop\\2026\\converted_3karko for files from 3-karko\\files
"""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pyembroidery as pe
from dst_ai.engine import wilcom

DESKTOP_LIB = r"C:\Users\djall\Desktop\2026"
TELEGRAM_SOURCES = [
    (r"C:\Users\djall\Downloads\Telegram Desktop\3-karko\files", os.path.join(DESKTOP_LIB, "converted_3karko")),
    (r"C:\Users\djall\Downloads\Telegram Desktop\4", os.path.join(DESKTOP_LIB, "converted_4")),
    (r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-11\files", os.path.join(DESKTOP_LIB, "converted_2026_12_11")),
    (r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-13\files", os.path.join(DESKTOP_LIB, "converted_2026_12_13")),
    (r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-17\files", os.path.join(DESKTOP_LIB, "converted_2026_12_17")),
]
SKIP_DIRS = ("DST_AI", "تصاميم_جديدة", ".git", "__pycache__")
TARGET_EXTS = (".emb", ".pes", ".dsb", ".jef", ".vp3", ".xxx", ".dgt")


def collect_pairs():
    pairs = []
    # 1. Desktop\2026
    for dp, dirs, files in os.walk(DESKTOP_LIB):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext not in TARGET_EXTS:
                continue
            src = os.path.join(dp, f)
            dst = os.path.splitext(src)[0] + ".dst"
            if os.path.exists(dst) and os.path.getsize(dst) > 0:
                continue
            pairs.append((ext, src, dst))

    # 2. Telegram sources
    for src_root, out_root in TELEGRAM_SOURCES:
        if not os.path.isdir(src_root):
            continue
        for dp, dirs, files in os.walk(src_root):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext not in TARGET_EXTS:
                    continue
                src = os.path.join(dp, f)
                rel = os.path.relpath(dp, src_root)
                out_dir = out_root if rel == "." else os.path.join(out_root, rel)
                dst = os.path.join(out_dir, os.path.splitext(f)[0] + ".dst")
                if os.path.exists(dst) and os.path.getsize(dst) > 0:
                    continue
                pairs.append((ext, src, dst))
    return pairs


def convert_with_pyembroidery(src, dst):
    try:
        ep = pe.read(src)
        if ep is None or not getattr(ep, "stitches", None):
            return False, "empty_or_unreadable"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        pe.write(ep, dst)
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            return True, None
        return False, "zero_size_output"
    except Exception as exc:
        return False, str(exc)


def main():
    pairs = collect_pairs()
    counts = {ext: 0 for ext in TARGET_EXTS}
    for ext, _, _ in pairs:
        counts[ext] += 1
    print(f"Pending conversions: {len(pairs)} -> {counts}", flush=True)

    stats = {
        ext: {"ok": 0, "fail": 0} for ext in TARGET_EXTS
    }
    wilcom_queue = []

    for ext, src, dst in pairs:
        if ext in (".pes", ".dsb", ".jef", ".vp3", ".xxx"):
            ok, _err = convert_with_pyembroidery(src, dst)
            if ok:
                stats[ext]["ok"] += 1
            else:
                wilcom_queue.append((ext, src, dst))
        elif ext == ".emb":
            wilcom_queue.append((ext, src, dst))
        elif ext == ".dgt":
            # Quick check with pyembroidery; Wilcom does not list .dgt in READ_EXT
            ok, _err = convert_with_pyembroidery(src, dst)
            if ok:
                stats[ext]["ok"] += 1
            else:
                stats[ext]["fail"] += 1

    print(f"After pyembroidery pass: {stats}; queuing {len(wilcom_queue)} files for Wilcom...", flush=True)

    if wilcom_queue:
        if not wilcom.available():
            print("ERROR: Wilcom engine is not available!", flush=True)
            for ext, _, _ in wilcom_queue:
                stats[ext]["fail"] += 1
        else:
            for _, _, dst in wilcom_queue:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
            batch_size = 50
            for start in range(0, len(wilcom_queue), batch_size):
                batch = wilcom_queue[start:start + batch_size]
                res = wilcom.convert_many([(s, d) for _, s, d in batch], timeout_each=90)
                for (ext, _, _), r in zip(batch, res):
                    if r.get("ok"):
                        stats[ext]["ok"] += 1
                    else:
                        stats[ext]["fail"] += 1
                done = min(start + batch_size, len(wilcom_queue))
                print(f"Wilcom progress: {done}/{len(wilcom_queue)} -> {stats}", flush=True)

    print("FINAL CONVERSION STATS:", stats, flush=True)


if __name__ == "__main__":
    main()
