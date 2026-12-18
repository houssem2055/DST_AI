# -*- coding: utf-8 -*-
"""Link 3-karko photos and videos with .dst embroidery files to produce:
1) Enriched text Planner examples (training/data/media_planner_train.jsonl & val.jsonl)
2) Vision-Language (Image-to-DST) paired datasets (training/vision_data/vision_pairs.jsonl & vision_chat_sft.jsonl)

Everything stays strictly local (references local photo/video/.dst paths; never uploads raw media).
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import garment_analysis as GA
from dst_ai.engine import embroidery_engine as eng

TELEGRAM_EXPORTS = [
    ("3-karko", r"C:\Users\djall\Downloads\Telegram Desktop\3-karko", r"C:\Users\djall\Desktop\2026\converted_3karko"),
    ("4", r"C:\Users\djall\Downloads\Telegram Desktop\4", r"C:\Users\djall\Desktop\2026\converted_4"),
    ("ChatExport_2026-12-11", r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-11", r"C:\Users\djall\Desktop\2026\converted_2026_12_11"),
    ("ChatExport_2026-12-13", r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-13", r"C:\Users\djall\Desktop\2026\converted_2026_12_13"),
    ("ChatExport_2026-12-17", r"C:\Users\djall\Downloads\Telegram Desktop\ChatExport_2026-12-17", r"C:\Users\djall\Desktop\2026\converted_2026_12_17"),
]
STYLES_JSON = os.path.join(HERE, "motif_data", "styles.json")

VISION_DIR = os.path.join(HERE, "vision_data")
DATA_DIR = os.path.join(HERE, "data")

EMB_EXTS = (".dst", ".pes", ".emb", ".dgt", ".dsb", ".jef", ".exp", ".vp3", ".xxx")
IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp")
VID_EXTS = (".mp4", ".mov", ".avi", ".mkv")

PART_MAP = {
    "neck": "neck",
    "chest": "neck",
    "back": "back",
    "sleeve": "sleeve",
    "dfara": "dfara",
    "bottom": "dfara",
    "trousers": "trousers",
    "strip": "strip",
}

STYLE_TO_TECH = {
    "فتلة (خطوط فقط)": "fetla",
    "طرز كاراكو (ساتان منحني، لون واحد)": "terz",
    "مجبود": "majboud",
    "هندسي ملوّن (قبائلي/بربري)": "geometric",
    "طرز ملوّن مختلط": "terz",
}

FAMILY_AR = {
    "karakou": "كراكو",
    "caftan": "قفطان",
    "gandoura": "قندورة",
    "kabyle": "قبائلي",
    "chaoui": "شاوي",
    "robe": "روبة",
}

PART_AR = {
    "neck": "رقبة",
    "sleeve": "كم",
    "dfara": "ضفيرة",
    "back": "ظهر",
    "trousers": "سروال",
    "strip": "حافة أمامية",
}

TECH_AR = {
    "fetla": "فتلة",
    "majboud": "مجبود",
    "terz": "طرز",
    "geometric": "هندسي",
}


def text_of(m):
    t = m.get("text", "")
    if isinstance(t, list):
        t = "".join(x if isinstance(x, str) else x.get("text", "") for x in t)
    return t.strip()


def _load_messages_resilient(result_path):
    raw = open(result_path, encoding="utf-8", errors="replace").read()
    try:
        return json.loads(raw).get("messages", [])
    except json.JSONDecodeError:
        idx = raw.find('"messages"')
        if idx < 0:
            return []
        arr_start = raw.find("[", idx)
        if arr_start < 0:
            return []
        dec = json.JSONDecoder()
        msgs = []
        pos = arr_start + 1
        n = len(raw)
        while pos < n:
            while pos < n and raw[pos] in " \t\r\n,":
                pos += 1
            if pos >= n or raw[pos] == "]":
                break
            try:
                obj, end = dec.raw_decode(raw, pos)
                if isinstance(obj, dict):
                    msgs.append(obj)
                pos = end
            except json.JSONDecodeError:
                break
        print(f"Recovered {len(msgs)} messages from truncated {result_path}", flush=True)
        return msgs


def group_posts(tg_dir):
    result_path = os.path.join(tg_dir, "result.json")
    if not os.path.exists(result_path):
        return []
    messages = _load_messages_resilient(result_path)
    out, cur, last = [], None, None
    for m in messages:
        if m.get("type") != "message":
            continue
        t = int(m["date_unixtime"])
        if cur is None or t - last > 90 or m.get("from_id") != cur["from_id"]:
            cur = {
                "id": m["id"],
                "date": m["date"],
                "from_id": m.get("from_id"),
                "photos": [],
                "videos": [],
                "video_thumbs": [],
                "files": [],
                "text": [],
            }
            out.append(cur)
        last = t
        if m.get("photo"):
            p = os.path.join(tg_dir, m["photo"])
            if os.path.exists(p):
                cur["photos"].append(p)
        f = m.get("file")
        if f:
            fp = os.path.join(tg_dir, f)
            ext = os.path.splitext(f)[1].lower()
            if ext in EMB_EXTS:
                if os.path.exists(fp):
                    cur["files"].append(fp)
            elif ext in IMG_EXTS:
                if os.path.exists(fp):
                    cur["photos"].append(fp)
            elif ext in VID_EXTS:
                if os.path.exists(fp):
                    cur["videos"].append(fp)
        th = m.get("thumbnail")
        if th:
            tp = os.path.join(tg_dir, th)
            if os.path.exists(tp):
                cur["video_thumbs"].append(tp)
        tx = text_of(m)
        if tx:
            cur["text"].append(tx)
    return out


def resolve_dst(src_path, tg_dir, conv_dir):
    ext = os.path.splitext(src_path)[1].lower()
    if ext == ".dst" and os.path.exists(src_path):
        return src_path
    for base in (os.path.join(tg_dir, "files"), tg_dir):
        if os.path.isdir(base) and src_path.startswith(base):
            rel = os.path.relpath(src_path, base)
            cand = os.path.join(conv_dir, os.path.splitext(rel)[0] + ".dst")
            if os.path.exists(cand) and os.path.getsize(cand) > 0:
                return cand
    return None


def _parse_dst_header(path):
    try:
        with open(path, "rb") as f:
            hdr = f.read(512).decode("ascii", errors="ignore")
        vals = {}
        for part in hdr.splitlines():
            if ":" in part:
                k, v = part.split(":", 1)
                vals[k.strip().upper()] = v.strip()
        st = int(vals.get("ST", 0) or 0)
        px = int(vals.get("+X", 0) or 0)
        mx = int(vals.get("-X", 0) or 0)
        py = int(vals.get("+Y", 0) or 0)
        my = int(vals.get("-Y", 0) or 0)
        if st > 0 and (px + mx) > 0 and (py + my) > 0:
            return st, round((px + mx) / 10.0, 1), round((py + my) / 10.0, 1)
    except Exception:
        pass
    return None


def inspect_dst(path, styles_map):
    parsed = _parse_dst_header(path)
    if parsed is not None:
        stitches, w_mm, h_mm = parsed
    else:
        try:
            pat = eng.read_dst_fast(path)
            x0, y0, x1, y1 = pat.bounds()
            w_mm = round((x1 - x0) / 10.0, 1)
            h_mm = round((y1 - y0) / 10.0, 1)
            stitches = len(pat.stitches)
        except Exception:
            return None
    g, pc = GA.tag(path)
    part = PART_MAP.get(pc, "neck")
    fam = g.rstrip("?") if g and g != "unknown" else "karakou"
    if fam not in FAMILY_AR:
        fam = "karakou"
    st = styles_map.get(path) or styles_map.get(os.path.basename(path)) or ""
    tech = STYLE_TO_TECH.get(st, "terz")
    return {
        "path": path,
        "name": os.path.basename(path),
        "family": fam,
        "part": part,
        "technique": tech,
        "style": st,
        "stitches": stitches,
        "width_mm": w_mm,
        "height_mm": h_mm,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(VISION_DIR, exist_ok=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    styles_raw = {}
    if os.path.exists(STYLES_JSON):
        styles_raw = json.load(open(STYLES_JSON, encoding="utf-8"))
        if isinstance(styles_raw, dict) and "files" in styles_raw:
            styles_raw = styles_raw["files"]

    vision_pairs = []
    planner_examples = []

    total_imgs_linked = 0
    total_vids_linked = 0
    total_dsts_linked = 0

    for src_name, tg_dir, conv_dir in TELEGRAM_EXPORTS:
        posts = group_posts(tg_dir)
        for p in posts:
            dst_infos = []
            seen_dst = set()
            for f in p["files"]:
                d = resolve_dst(f, tg_dir, conv_dir)
                if d and d not in seen_dst:
                    seen_dst.add(d)
                    info = inspect_dst(d, styles_raw)
                    if info and info["stitches"] > 20:
                        dst_infos.append(info)

            images = list(dict.fromkeys(p["photos"] + p["video_thumbs"]))
            videos = list(dict.fromkeys(p["videos"]))
            if not dst_infos or (not images and not videos):
                continue

            fams = [d["family"] for d in dst_infos]
            fam = max(set(fams), key=fams.count)
            techs = [d["technique"] for d in dst_infos]
            tech = max(set(techs), key=techs.count)

            total_imgs_linked += len(images)
            total_vids_linked += len(videos)
            total_dsts_linked += len(dst_infos)

            pair = {
                "source": src_name,
                "post_id": p["id"],
                "date": p["date"],
                "family": fam,
                "technique": tech,
                "text": p["text"],
                "images": images,
                "videos": videos,
                "dst_files": dst_infos,
            }
            vision_pairs.append(pair)

            # Build planner SFT examples aligned with DST_AI Planner JSON schema
            for d in dst_infos[:4]:
                w_cm = d["width_mm"] / 10.0
                if not (5.0 <= w_cm <= 120.0):
                    continue
                w_int = max(5, round(w_cm))
                plan = {
                    "mode": "karakou",
                    "part": d["part"],
                    "technique": d["technique"],
                    "width_cm": w_int,
                }
                if fam != "karakou":
                    plan["family"] = fam
                fam_ar = FAMILY_AR.get(fam, "كراكو")
                part_ar = PART_AR.get(d["part"], "رقبة")
                tech_ar = TECH_AR.get(d["technique"], "طرز")
                prompts = [
                    ("msa", f"صمم لي {part_ar} {fam_ar} ب{tech_ar} عرض {w_int} سم"),
                    ("dz", f"نحب {part_ar} تاع {fam_ar} ب{tech_ar} عرض {w_int} سم"),
                    ("en", f"design {fam} {d['part']} {d['technique']} {w_int} cm"),
                ]
                for lang_code, pr in prompts:
                    planner_examples.append({
                        "messages": [
                            {"role": "system", "content": "Convert the embroidery request into a DST_AI plan. Reply with JSON only."},
                            {"role": "user", "content": pr},
                            {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False, separators=(",", ":"))},
                        ],
                        "lang": lang_code,
                    })

    # Write vision_pairs.jsonl
    pairs_path = os.path.join(VISION_DIR, "vision_pairs.jsonl")
    with open(pairs_path, "w", encoding="utf-8") as f:
        for row in vision_pairs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # Write vision_chat_sft.jsonl (multimodal SFT format for Qwen2.5-VL / Gemma-3)
    sft_path = os.path.join(VISION_DIR, "vision_chat_sft.jsonl")
    with open(sft_path, "w", encoding="utf-8") as f:
        for row in vision_pairs:
            if not row["images"]:
                continue
            img0 = row["images"][0]
            parts_summary = [
                {
                    "part": d["part"],
                    "technique": d["technique"],
                    "width_cm": round(d["width_mm"] / 10.0, 1),
                    "height_cm": round(d["height_mm"] / 10.0, 1),
                    "stitches": d["stitches"],
                }
                for d in row["dst_files"]
            ]
            target = {
                "mode": "karakou",
                "family": row["family"],
                "technique": row["technique"],
                "pieces": parts_summary,
            }
            ex = {
                "messages": [
                    {
                        "role": "system",
                        "content": "Analyze the Algerian traditional embroidery garment image and output the exact DST_AI piece plan in JSON.",
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "image": img0},
                            {"type": "text", "text": "حلّل صورة الموديل وأخرج خطة التطريز والقطع بصيغة JSON."},
                        ],
                    },
                    {
                        "role": "assistant",
                        "content": json.dumps(target, ensure_ascii=False),
                    },
                ]
            }
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    # Split planner_examples 90/10 and save media_planner_train/val.jsonl
    random.seed(42)
    random.shuffle(planner_examples)
    split = int(len(planner_examples) * 0.9)
    tr_path = os.path.join(DATA_DIR, "media_planner_train.jsonl")
    va_path = os.path.join(DATA_DIR, "media_planner_val.jsonl")
    with open(tr_path, "w", encoding="utf-8") as f:
        for ex in planner_examples[:split]:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")
    with open(va_path, "w", encoding="utf-8") as f:
        for ex in planner_examples[split:]:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    print(
        f"Paired posts: {len(vision_pairs)} | images+thumbs: {total_imgs_linked} | "
        f"videos: {total_vids_linked} | dst_files: {total_dsts_linked}"
    )
    print(
        f"Planner examples: train={split}, val={len(planner_examples) - split} -> {tr_path}"
    )
    print(f"Vision SFT examples: {len(vision_pairs)} -> {sft_path}")


if __name__ == "__main__":
    main()
