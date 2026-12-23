#!/usr/bin/env python3
"""Sync 2027 Jan-May CCF A/B conference deadlines from ccfddl/ccf-deadlines.

Reads:
  - data/ccf_2026_ab.json   (authoritative CCF 7th Edition 2026 Rank A/B list)
  - data/overrides.json     (official 2027 CFP overrides & historical rules)
  - <ccfddl-dir>/conference/*/*.yml

Writes:
  - data/ccf_ab_jan_may_2027.json  (structured JSON array of deadline rounds)
  - data/deadlines.js              (browser-ready JS payload with sync metadata)

Precedence per conference:
  1. Confirmed 2027 Jan-May entries directly in ccfddl (automatically supersedes overrides/estimates)
  2. Official 2027 CFP entries in data/overrides.json (fallback until PR'd to ccfddl, or unindexed venues like I3D)
  3. Historical 2025/2026 Jan-May projection (skipped for excluded biennial/shifted venues)
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta

import yaml

TARGET_YEAR = 2027
MONTH_MIN, MONTH_MAX = 1, 5

CAT_MAP = {
    "计算机体系结构/并行与分布计算/存储系统": ("DS", "体系结构/并行/存储"),
    "计算机网络": ("NW", "计算机网络"),
    "网络与信息安全": ("SC", "网络与信息安全"),
    "软件工程/系统软件/程序设计语言": ("SE", "软件工程/系统/语言"),
    "数据库/数据挖掘/内容检索": ("DB", "数据库/数据挖掘/检索"),
    "计算机科学理论": ("CT", "计算机科学理论"),
    "计算机图形学与多媒体": ("CG", "图形学与多媒体"),
    "人工智能": ("AI", "人工智能"),
    "人机交互与普适计算": ("HI", "人机交互与普适计算"),
    "交叉/综合/新兴": ("MX", "交叉/综合/新兴"),
}


def extract_dblp_slug(url: str) -> str:
    m = re.search(r"/db/conf/([^/]+)", url or "")
    return m.group(1).lower() if m else ""


def clean_abbr(abbr: str) -> str:
    return re.sub(r"（.*?）|\(.*?\)", "", abbr or "").strip()


def parse_dt(s):
    if not s or str(s).strip().upper() == "TBD":
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def clean_round_label(comment: str, abbr_short: str, month: int) -> str:
    if abbr_short == "VLDB":
        return f"{month}月滚动轮"
    if not comment:
        return "主会常规轮"
    c = comment.strip()
    low = c.lower()
    if any(k in low for k in ("cycle 1", "round 1", "first round", "submission r1")):
        return "第 1 轮 (Cycle 1)"
    if any(k in low for k in ("cycle 2", "round 2", "second round", "submission r2")):
        return "第 2 轮 (Cycle 2)"
    if any(k in low for k in ("3rd", "round 3", "cycle 3")):
        return "第 3 轮 (Cycle 3)"
    if "winter" in low:
        return "冬季轮 (Winter)"
    if "spring" in low:
        return "春季轮 (Spring)"
    if "summer" in low:
        return "夏季轮 (Summer)"
    if "arr" in low:
        return "ARR 截稿"
    if "tches" in low:
        return "TCHES 季度轮"
    if "tosc" in low:
        return "ToSC 季度轮"
    if "research" in low:
        return "Research Track"
    if "main track" in low:
        return "Main Track"
    if "proceedings" in low:
        return "Proceedings Track"
    if "regular" in low:
        return "主会常规轮"
    return c if len(c) <= 22 else "主会常规轮"


def sanitize_note(note: str) -> str:
    nt = re.sub(r"\s+", " ", (note or "")).strip()
    if len(nt) > 110:
        nt = nt[:107].rstrip() + "..."
    return nt


def get_git_meta(repo_dir: str):
    try:
        sha = subprocess.check_output(
            ["git", "-C", repo_dir, "rev-parse", "--short", "HEAD"], text=True
        ).strip()
        date_str = subprocess.check_output(
            ["git", "-C", repo_dir, "log", "-1", "--format=%cs"], text=True
        ).strip()
        return sha, date_str
    except Exception:
        return "unknown", ""


def load_ccfddl(conf_dir: str):
    entries = []
    for path in sorted(glob.glob(os.path.join(conf_dir, "*", "*.yml"))):
        try:
            with open(path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except Exception as exc:
            print(f"[warn] Skipping malformed YAML {path}: {exc}", file=sys.stderr)
            continue
        if not isinstance(data, list):
            continue
        for item in data:
            if isinstance(item, dict):
                entries.append(item)
    return entries


def build_matcher(ddl_entries):
    by_dblp = defaultdict(list)
    by_title = defaultdict(list)
    for d in ddl_entries:
        if d.get("dblp"):
            by_dblp[str(d["dblp"]).strip().lower()].append(d)
        if d.get("title"):
            by_title[str(d["title"]).strip().lower()].append(d)

    def match(c):
        slug = extract_dblp_slug(c["url"])
        abbr_l = clean_abbr(c["abbr"]).lower()
        if abbr_l in by_title:
            cands = by_title[abbr_l]
            for x in cands:
                if str(x.get("dblp", "")).lower() == slug:
                    return x
            return cands[0]
        if slug in by_dblp:
            cands = by_dblp[slug]
            for x in cands:
                if str(x.get("title", "")).lower() == abbr_l:
                    return x
            for x in cands:
                if (x.get("rank") or {}).get("ccf") == c["rank"]:
                    return x
            return cands[0]
        for d in ddl_entries:
            dt = str(d.get("title", "")).lower()
            if abbr_l and abbr_l.replace(" ", "") == dt.replace(" ", ""):
                return d
            if c["full_name"].lower() == str(d.get("description", "")).lower():
                return d
        return None

    return match


def sync(repo_root: str, ccfddl_dir: str):
    data_dir = os.path.join(repo_root, "data")
    with open(os.path.join(data_dir, "ccf_2026_ab.json"), encoding="utf-8") as f:
        ccf_ab = json.load(f)
    with open(os.path.join(data_dir, "overrides.json"), encoding="utf-8") as f:
        overrides = json.load(f)

    web_confirmed = overrides.get("web_confirmed", {})
    verified_future_meta = overrides.get("verified_future_meta", {})
    excluded_hist = set(overrides.get("excluded_historical_fallback", []))
    extra_notes = overrides.get("extra_notes", {})

    ddl_entries = load_ccfddl(os.path.join(ccfddl_dir, "conference"))
    if len(ddl_entries) < 200:
        raise RuntimeError(f"Unexpectedly few ccfddl entries loaded: {len(ddl_entries)}")

    match_ddl = build_matcher(ddl_entries)
    events = []

    for c in ccf_ab:
        abbr_short = clean_abbr(c["abbr"])
        sub_code, cat_short = CAT_MAP[c["category"]]
        d = match_ddl(c)
        confs = sorted((d.get("confs") or []), key=lambda x: x.get("year") or 0) if d else []

        # 1) Confirmed TARGET_YEAR Jan-May directly from ccfddl (highest priority!)
        found_target = []
        for cf in confs:
            for t in (cf.get("timeline") or []):
                dl = parse_dt(t.get("deadline"))
                ab = parse_dt(t.get("abstract_deadline"))
                if dl and dl.year == TARGET_YEAR and MONTH_MIN <= dl.month <= MONTH_MAX:
                    found_target.append((cf, t, dl, ab))

        if found_target:
            seen_dates = set()
            for cf, t, dl, ab in found_target:
                dl_str = dl.strftime("%Y-%m-%d")
                if dl_str in seen_dates:
                    continue
                seen_dates.add(dl_str)
                comment = sanitize_note(str(t.get("comment") or ""))
                events.append({
                    "abbr": c["abbr"],
                    "abbr_short": abbr_short,
                    "full_name": c["full_name"],
                    "rank": c["rank"],
                    "category": c["category"],
                    "cat_code": sub_code,
                    "cat_short": cat_short,
                    "publisher": c["publisher"],
                    "dblp_url": c["url"],
                    "link": cf.get("link") or c["url"],
                    "status": "confirmed",
                    "deadline": dl_str,
                    "abstract": ab.strftime("%Y-%m-%d") if ab else "",
                    "month": dl.month,
                    "day": dl.day,
                    "tz": cf.get("timezone") or "AoE",
                    "conf_year": cf.get("year") or TARGET_YEAR,
                    "conf_date": str(cf.get("date") or "TBD"),
                    "place": str(cf.get("place") or "TBD"),
                    "round": clean_round_label(comment, abbr_short, dl.month),
                    "note": comment,
                    "ref_date": "",
                    "source": "ccfddl",
                })
            # VLDB monthly rolling: add Apr 1 / May 1 estimated rounds if ccfddl doesn't list Vol.21 yet
            if abbr_short == "VLDB":
                for m_num in (4, 5):
                    dl_str = f"{TARGET_YEAR}-0{m_num}-01"
                    if dl_str not in seen_dates:
                        events.append({
                            "abbr": c["abbr"],
                            "abbr_short": abbr_short,
                            "full_name": c["full_name"],
                            "rank": c["rank"],
                            "category": c["category"],
                            "cat_code": sub_code,
                            "cat_short": cat_short,
                            "publisher": c["publisher"],
                            "dblp_url": c["url"],
                            "link": "https://www.vldb.org/2027/",
                            "status": "estimated",
                            "deadline": dl_str,
                            "abstract": f"{TARGET_YEAR}-0{m_num - 1}-25",
                            "month": m_num,
                            "day": 1,
                            "tz": "UTC-8",
                            "conf_year": TARGET_YEAR + 1,
                            "conf_date": "TBD",
                            "place": "TBD",
                            "round": f"{m_num}月滚动轮 (Vol.21)",
                            "note": "PVLDB 每月 1 日滚动截稿（Vol.21 预计自 2027 年 4 月起）",
                            "ref_date": f"{TARGET_YEAR - 1}-0{m_num}-01",
                            "source": "往年参考",
                        })
            continue

        # 2) Official 2027 CFP override (when ccfddl hasn't added 2027 Jan-May yet)
        if abbr_short in web_confirmed:
            for item in web_confirmed[abbr_short]:
                dl = datetime.strptime(item["deadline"], "%Y-%m-%d")
                events.append({
                    "abbr": c["abbr"],
                    "abbr_short": abbr_short,
                    "full_name": c["full_name"],
                    "rank": c["rank"],
                    "category": c["category"],
                    "cat_code": sub_code,
                    "cat_short": cat_short,
                    "publisher": c["publisher"],
                    "dblp_url": c["url"],
                    "link": item.get("link") or c["url"],
                    "status": "confirmed",
                    "deadline": item["deadline"],
                    "abstract": item.get("abstract", ""),
                    "month": dl.month,
                    "day": dl.day,
                    "tz": item.get("tz", "AoE"),
                    "conf_year": item.get("conf_year", TARGET_YEAR),
                    "conf_date": item.get("date") or "TBD",
                    "place": item.get("place") or "TBD",
                    "round": item.get("round") or "主会常规轮",
                    "note": item.get("note", ""),
                    "ref_date": "",
                    "source": "官网CFP",
                })
            continue

        # 3) Historical 2025/2026 Jan-May projection (unless explicitly excluded)
        if abbr_short in excluded_hist or not confs:
            continue

        hist_items = []
        for cf in confs:
            for t in (cf.get("timeline") or []):
                dl = parse_dt(t.get("deadline"))
                ab = parse_dt(t.get("abstract_deadline"))
                if dl and dl.year in (TARGET_YEAR - 2, TARGET_YEAR - 1) and MONTH_MIN <= dl.month <= MONTH_MAX:
                    hist_items.append((cf, t, dl, ab))
        if not hist_items:
            continue

        max_dl_year = max(x[2].year for x in hist_items)
        latest_hist = [x for x in hist_items if x[2].year == max_dl_year]
        by_yr = {x.get("year"): x for x in confs if x.get("year")}
        seen_proj = set()

        for cf, t, dl, ab in latest_hist:
            proj_day = min(dl.day, 28) if dl.month == 2 else dl.day
            proj_dl = f"{TARGET_YEAR}-{dl.month:02d}-{proj_day:02d}"
            if proj_dl in seen_proj:
                continue
            seen_proj.add(proj_dl)

            proj_ab = ""
            if ab:
                ab_day = min(ab.day, 28) if ab.month == 2 else ab.day
                ab_yr = TARGET_YEAR if ab.year == dl.year else TARGET_YEAR - 1
                proj_ab = f"{ab_yr}-{ab.month:02d}-{ab_day:02d}"

            shift = TARGET_YEAR - dl.year
            target_conf_year = (cf.get("year") or dl.year) + shift
            future_cf = by_yr.get(target_conf_year)

            if abbr_short in verified_future_meta:
                conf_date, place = verified_future_meta[abbr_short]
                conf_date = conf_date or "TBD"
                place = place or "TBD"
            elif future_cf:
                cd = str(future_cf.get("date") or "TBD")
                pl = str(future_cf.get("place") or "TBD")
                if any(y in cd for y in ("2024", "2025", "2026")):
                    cd = "TBD"
                conf_date, place = cd, pl
            else:
                conf_date, place = "TBD", "TBD"

            link = (future_cf.get("link") if future_cf and future_cf.get("link") else None) or cf.get("link") or c["url"]
            comment = str(t.get("comment") or "").strip()
            note = extra_notes.get(abbr_short, f"2027 年截稿日尚未公布，参考往年日期 {dl.strftime('%Y-%m-%d')}")

            events.append({
                "abbr": c["abbr"],
                "abbr_short": abbr_short,
                "full_name": c["full_name"],
                "rank": c["rank"],
                "category": c["category"],
                "cat_code": sub_code,
                "cat_short": cat_short,
                "publisher": c["publisher"],
                "dblp_url": c["url"],
                "link": link,
                "status": "estimated",
                "deadline": proj_dl,
                "abstract": proj_ab,
                "month": dl.month,
                "day": proj_day,
                "tz": cf.get("timezone") or "AoE",
                "conf_year": target_conf_year,
                "conf_date": conf_date,
                "place": place,
                "round": clean_round_label(comment, abbr_short, dl.month),
                "note": note,
                "ref_date": dl.strftime("%Y-%m-%d"),
                "source": "往年参考",
            })

    events.sort(key=lambda e: (e["deadline"], 0 if e["rank"] == "A" else 1, e["abbr_short"]))

    # Sanity assertions before writing
    if len(events) < 80:
        raise RuntimeError(f"Sanity check failed: only {len(events)} events produced")
    dups = [k for k, v in Counter((e["abbr_short"], e["deadline"]) for e in events).items() if v > 1]
    if dups:
        raise RuntimeError(f"Duplicate (abbr_short, deadline) entries detected: {dups}")

    # Build compact rows for browser JS payload
    compact_rows = []
    for idx, e in enumerate(events, 1):
        nt = e["note"]
        if nt.startswith("2027 年截稿日尚未公布，参考往年日期 "):
            nt = ""
        compact_rows.append([
            idx,
            e["abbr"],
            e["full_name"],
            e["rank"],
            e["cat_code"],
            e["deadline"],
            e["abstract"],
            1 if e["status"] == "confirmed" else 0,
            e["tz"],
            e["conf_year"],
            "" if e["conf_date"] == "TBD" else e["conf_date"],
            "" if e["place"] == "TBD" else e["place"],
            "" if e["round"] == "主会常规轮" else e["round"],
            nt,
            e["ref_date"],
            e["link"],
            e["dblp_url"],
            e["publisher"],
        ])

    ccfddl_sha, ccfddl_date = get_git_meta(ccfddl_dir)
    now_utc = datetime.now(timezone.utc)
    now_bj = now_utc.astimezone(timezone(timedelta(hours=8)))

    # Write clean structured JSON
    json_path = os.path.join(data_dir, "ccf_ab_jan_may_2027.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # Write browser-ready JS payload (works on both GitHub Pages & file://)
    payload = {
        "updated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_at_bj": now_bj.strftime("%Y-%m-%d %H:%M"),
        "ccfddl_commit": ccfddl_sha,
        "ccfddl_date": ccfddl_date,
        "rows": compact_rows,
    }
    js_path = os.path.join(data_dir, "deadlines.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by scripts/sync_ccfddl.py — DO NOT EDIT MANUALLY\n")
        f.write("window.CCF_DEADLINES_PAYLOAD = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    # Keep data/policies.js synced from data/policies.json if present
    policies_json_path = os.path.join(data_dir, "policies.json")
    if os.path.exists(policies_json_path):
        with open(policies_json_path, encoding="utf-8") as pf:
            policies_obj = json.load(pf)
        with open(os.path.join(data_dir, "policies.js"), "w", encoding="utf-8") as pjf:
            pjf.write("// Generated from data/policies.json — Official CFP submission policies\n")
            pjf.write("window.CCF_POLICIES = ")
            json.dump(policies_obj, pjf, ensure_ascii=False, separators=(",", ":"))
            pjf.write(";\n")

    uniq_confs = {(e["abbr_short"], e["category"]) for e in events}
    conf_rounds = sum(e["status"] == "confirmed" for e in events)
    est_rounds = len(events) - conf_rounds
    print(
        f"Synced successfully: {len(events)} rounds ({len(uniq_confs)} unique conferences) | "
        f"confirmed={conf_rounds}, estimated={est_rounds} | ccfddl={ccfddl_sha} ({ccfddl_date})"
    )


def main():
    parser = argparse.ArgumentParser(description="Sync 2027 Jan-May CCF A/B deadlines from ccfddl")
    parser.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--ccfddl-dir", required=True, help="Path to local clone of ccfddl/ccf-deadlines")
    args = parser.parse_args()
    sync(args.repo_root, args.ccfddl_dir)


if __name__ == "__main__":
    main()
