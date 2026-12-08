#!/usr/bin/env python3
"""대학 하나를 data/regions/*.json 에 더하거나 고친다 — 지속적 업데이트용 도구.

패치 파일 형식 (예: docs/examples/patch-jeju.json 참고)
{
  "region": "06-jeju-tech",                  # data/regions/ 파일 이름
  "source": { "id": "jeju-2028", "title": "...", "publisher": "...", "url": "..." },   # 선택
  "university": {
     "id": "jeju", "name": "제주대학교", "short": "제주대", "area": "제주",
     "sourceId": "jeju-2028", "status": "official-direct", "statusLabel": "대학 입학처 원문",
     "units": [
       { "id": "jeju-humanities", "college": "인문대학", "name": "국어국문학과", "kind": "specified",
         "core": { "subjects": [], "areas": ["국어","사회"], "choices": [], "text": "국어, 사회" },
         "recommended": { "subjects": ["문학"], "areas": [], "choices": [], "text": "문학" },
         "note": "" }
     ]
  }
}

검사(--check)에서 막는 것
  · 카탈로그에 없는 과목명, 알 수 없는 교과군·상태·kind
  · id 중복(다른 대학을 덮어쓰려는 경우)
  · official 인데 과목·교과·서술이 모두 빈 경우
  · 출처(sourceId)가 sources.json 에도 patch 에도 없는 경우

사용법
  python3 tools/merge_data.py --file patch.json --check     # 검사만
  python3 tools/merge_data.py --file patch.json --write     # 반영 + build + validate
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGION_DIR = ROOT / "data" / "regions"
SOURCES = ROOT / "data" / "sources.json"
CURRICULUM = ROOT / "data" / "curriculum.json"

AREAS = {
    "국어", "수학", "영어", "사회", "과학", "한국사", "체육", "예술",
    "기술·가정/정보", "제2외국어/한문", "교양",
}
STATUSES = {"official", "official-direct", "no_spec", "unverified"}
KINDS = {"specified", "no_spec"}


def norm(name: str) -> str:
    s = re.sub(r"[\s\u00a0]", "", name)
    return s.replace("I", "Ⅰ").replace("II", "Ⅱ")


def curriculum_keys() -> set[str]:
    data = json.loads(CURRICULUM.read_text(encoding="utf-8"))
    keys = set()
    for s in data["subjects"]:
        keys.add(norm(s["name"]))
        keys.add(s["key"])
    return keys


def check_patch(patch: dict) -> list[str]:
    errs: list[str] = []
    keys = curriculum_keys()
    region = patch.get("region")
    if not region or not (REGION_DIR / f"{region}.json").exists():
        return [f"region 이 없거나 권역 파일이 없습니다: {region}"]

    data = json.loads((REGION_DIR / f"{region}.json").read_text(encoding="utf-8"))
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    source_ids = {s["id"] for s in sources["sources"]}
    if patch.get("source"):
        for key in ("id", "title", "url"):
            if not patch["source"].get(key):
                errs.append(f"source.{key} 누락")
        source_ids.add(patch["source"].get("id", ""))

    u = patch.get("university")
    if not u:
        return errs + ["university 가 없습니다"]
    for key in ("id", "name", "short", "area", "sourceId", "status", "statusLabel"):
        if not u.get(key):
            errs.append(f"university.{key} 누락")
    if u.get("status") not in STATUSES:
        errs.append(f"알 수 없는 status: {u.get('status')}")
    if u.get("sourceId") not in source_ids:
        errs.append(f"출처를 찾을 수 없습니다: {u.get('sourceId')}")
    if u.get("region", region) != region:
        errs.append("university.region 과 patch.region 이 다릅니다")

    existing = {x["id"]: x for x in data["universities"]}
    if u.get("id") in existing and existing[u["id"]].get("name") != u.get("name"):
        errs.append(f"같은 id 의 다른 대학이 있습니다: {u['id']} ({existing[u['id']].get('name')})")

    units = u.get("units", [])
    if u.get("status") in ("official", "official-direct") and not units:
        errs.append("공식 자료 대학인데 모집단위가 없습니다")
    seen = set()
    for unit in units:
        uid = unit.get("id", "")
        if not uid:
            errs.append("모집단위 id 누락")
        if uid in seen:
            errs.append(f"모집단위 id 중복: {uid}")
        seen.add(uid)
        if not unit.get("name"):
            errs.append(f"{uid}: name 누락")
        if unit.get("kind", "specified") not in KINDS:
            errs.append(f"{uid}: kind {unit.get('kind')}")
        for key in ("core", "recommended"):
            cell = unit.get(key) or {}
            for s in cell.get("subjects", []):
                if norm(s) not in keys:
                    errs.append(f"{uid}: 카탈로그에 없는 과목 '{s}'")
            for a in cell.get("areas", []):
                if a not in AREAS:
                    errs.append(f"{uid}: 알 수 없는 교과군 '{a}'")
            for ch in cell.get("choices", []):
                for s in ch.get("from", []):
                    if norm(s) not in keys:
                        errs.append(f"{uid}: 택일 과목 '{s}' 미확인")
    return errs


def describe(patch: dict) -> str:
    u = patch["university"]
    units = u.get("units", [])
    with_subj = sum(
        1
        for x in units
        if (x.get("core") or {}).get("subjects") or (x.get("recommended") or {}).get("subjects")
    )
    action = "수정" if u["id"] in {x["id"] for x in json.loads((REGION_DIR / f"{patch['region']}.json").read_text(encoding="utf-8"))["universities"]} else "추가"
    return f"{patch['region']} · {u['name']} {action} · 모집단위 {len(units)}개(과목 있음 {with_subj}개)"


def apply(patch: dict) -> None:
    path = REGION_DIR / f"{patch['region']}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    u = dict(patch["university"])
    u.setdefault("region", patch["region"])
    for unit in u.get("units", []):
        unit.setdefault("kind", "specified")
        for key in ("core", "recommended"):
            cell = unit.get(key)
            if cell is None:
                unit[key] = {"subjects": [], "areas": [], "choices": [], "other": [], "text": ""}
            else:
                cell.setdefault("subjects", [])
                cell.setdefault("areas", [])
                cell.setdefault("choices", [])
                cell.setdefault("other", [])
                cell.setdefault("text", "")
    data["universities"] = [x for x in data["universities"] if x["id"] != u["id"]] + [u]
    data["universities"].sort(key=lambda x: x.get("name", ""))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if patch.get("source"):
        sources = json.loads(SOURCES.read_text(encoding="utf-8"))
        merged = {s["id"]: s for s in sources["sources"]}
        merged[patch["source"]["id"]] = patch["source"]
        sources["sources"] = list(merged.values())
        SOURCES.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="대학 하나를 권역 파일에 더하거나 고친다")
    ap.add_argument("--file", required=True, type=Path, help="패치 JSON 파일")
    ap.add_argument("--check", action="store_true", help="검사만 하고 쓰지 않는다")
    ap.add_argument("--write", action="store_true", help="반영하고 build·validate 까지 실행")
    args = ap.parse_args()

    if not args.check and not args.write:
        ap.error("--check 또는 --write 중 하나가 필요합니다")

    patch = json.loads(args.file.read_text(encoding="utf-8"))
    errs = check_patch(patch)
    if errs:
        print(f"검사 실패 {len(errs)}건:")
        for e in errs:
            print("  -", e)
        return 1
    print("검사 통과:", describe(patch))

    if args.check:
        print("(--check: 파일을 쓰지 않았습니다)")
        return 0

    apply(patch)
    print("반영 완료 → build_data.py, validate_data.py 실행")
    for cmd in (["python3", "tools/build_data.py"], ["python3", "tools/validate_data.py"]):
        res = subprocess.run(cmd, cwd=ROOT)
        if res.returncode != 0:
            return res.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
