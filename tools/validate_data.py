#!/usr/bin/env python3
"""데이터 검증 — 배포 전에 반드시 통과해야 한다.

검사 항목
  1. 스키마: 필수 키, status/kind 값, dataVersion·lastUpdated 형식
  2. 식별자: 대학 id 중복 없음, 대학 안에서 모집단위 id 중복 없음
  3. 과목: 모든 과목명이 2022 개정 교육과정 카탈로그(data/curriculum.json)에 있어야 한다
  4. 교과(군): 정해진 교과군 목록 안에 있어야 한다
  5. 출처: 과목을 담은 대학은 sourceId 가 있어야 한다 (지어낸 데이터 차단)
  6. 커버리지: data/meta.json 의 수치가 실제 데이터와 일치
  7. 권역: 파일명·region·대학의 region 이 서로 맞음

사용법: python3 tools/validate_data.py [-v]
종료 코드 0 = 통과, 1 = 실패
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from lib_subjects import ALIASES  # noqa: E402  (원문 표기 → 정식 과목명, 검증에 함께 쓴다)
REGION_DIR = ROOT / "data" / "regions"
CURRICULUM = ROOT / "data" / "curriculum.json"
META = ROOT / "data" / "meta.json"
SOURCES = ROOT / "data" / "sources.json"
POLICY = ROOT / "data" / "policy.json"
MILESTONES = ROOT / "data" / "milestones.json"
UNIVERSITIES = ROOT / "data" / "universities.json"

STATUSES = {"official", "official-direct", "no_spec", "unverified"}
KINDS = {"specified", "no_spec"}
AREAS = {
    "국어",
    "수학",
    "영어",
    "사회",
    "과학",
    "한국사",
    "체육",
    "예술",
    "기술·가정/정보",
    "제2외국어/한문",
    "교양",
}

errors: list[str] = []
warnings: list[str] = []
verbose = "-v" in sys.argv


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def norm(name: str) -> str:
    s = re.sub(r"[\s\u00a0·・]", "", name)
    # 로마숫자와 아라비아숫자를 같은 키로 본다(원문은 "영어1", 카탈로그는 "영어Ⅰ").
    return s.replace("Ⅲ", "3").replace("Ⅱ", "2").replace("Ⅰ", "1").replace("III", "3").replace("II", "2")


def main() -> int:
    curriculum = json.loads(CURRICULUM.read_text(encoding="utf-8"))
    subject_keys = set()
    for s in curriculum["subjects"]:
        subject_keys.add(norm(s["name"]))
        subject_keys.add(s["key"])
    assert curriculum["counts"]["total"] == len(curriculum["subjects"])
    if len(curriculum["gradeScale"]["noRank"]["subjects"]) != 9:
        err("사회·과학 융합선택 석차 미산출 과목이 9개가 아닙니다")

    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    source_ids = {s["id"] for s in sources["sources"]}
    for s in sources["sources"]:
        if not s.get("url") or not s.get("title"):
            err(f"출처 {s.get('id')}: title/url 누락")

    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    policy_ids = {p["id"] for p in policy["sources"]}
    for section in policy["sections"]:
        if section.get("sourceId") not in policy_ids:
            err(f"policy {section['id']}: 알 수 없는 sourceId {section.get('sourceId')}")

    milestones = json.loads(MILESTONES.read_text(encoding="utf-8"))
    total_items = 0
    for sem in milestones["semesters"]:
        ids = set()
        for item in sem["items"]:
            total_items += 1
            if item["id"] in ids:
                err(f"milestones {sem['id']}: 중복 id {item['id']}")
            ids.add(item["id"])
            for key in ("title", "detail", "tag"):
                if not item.get(key):
                    err(f"milestones {item['id']}: {key} 누락")
            if item["tag"] not in milestones["tags"]:
                err(f"milestones {item['id']}: 알 수 없는 tag {item['tag']}")
            if item.get("basis") and item["basis"] not in policy_ids and item["basis"] not in source_ids:
                err(f"milestones {item['id']}: 알 수 없는 basis {item['basis']}")
    if len(milestones["semesters"]) != 6:
        err("학기 마일스톤이 6개가 아닙니다")

    seen_universities: dict[str, str] = {}
    coverage = {"universities": 0, "units": 0, "unitsWithSubjects": 0}
    by_status: dict[str, int] = {}
    region_files = sorted(REGION_DIR.glob("*.json"))
    if not region_files:
        err("권역 파일이 없습니다")

    for path in region_files:
        region = json.loads(path.read_text(encoding="utf-8"))
        for key in ("schemaVersion", "region", "regionName", "dataVersion", "lastUpdated", "universities"):
            if key not in region:
                err(f"{path.name}: {key} 누락")
        if region["region"] != path.stem:
            err(f"{path.name}: region 값({region['region']})이 파일명과 다릅니다")
        if not re.fullmatch(r"20\d\d\.\d+", str(region.get("dataVersion", ""))):
            err(f"{path.name}: dataVersion 형식({region.get('dataVersion')})")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(region.get("lastUpdated", ""))):
            err(f"{path.name}: lastUpdated 형식")
        for u in region["universities"]:
            uid = u.get("id", "")
            if not uid:
                err(f"{path.name}: id 없는 대학 {u.get('name')}")
            if uid in seen_universities:
                err(f"대학 id 중복: {uid} ({seen_universities[uid]} / {path.name})")
            seen_universities[uid] = path.name
            if u.get("region") != region["region"]:
                err(f"{uid}: region({u.get('region')}) != 파일({region['region']})")
            if u.get("status") not in STATUSES:
                err(f"{uid}: 알 수 없는 status {u.get('status')}")
            if not u.get("statusLabel"):
                err(f"{uid}: statusLabel 누락")
            if u.get("status") != "unverified" and u.get("sourceId") not in source_ids:
                err(f"{uid}: 출처를 찾을 수 없음({u.get('sourceId')})")
            coverage["universities"] += 1
            by_status[u.get("status", "?")] = by_status.get(u.get("status", "?"), 0) + 1
            unit_ids = set()
            with_subjects = 0
            with_data = 0
            for unit in u.get("units", []):
                coverage["units"] += 1
                if unit.get("id") in unit_ids:
                    err(f"{uid}: 모집단위 id 중복 {unit.get('id')}")
                unit_ids.add(unit.get("id"))
                if unit.get("kind") not in KINDS:
                    err(f"{uid}/{unit.get('name')}: kind {unit.get('kind')}")
                if not unit.get("name"):
                    err(f"{uid}: 이름 없는 모집단위 {unit.get('id')}")
                for key in ("core", "recommended"):
                    cell = unit.get(key) or {}
                    raw = norm(cell.get("text") or "")
                    raw_choices = norm(" ".join(" ".join(c.get("from", [])) for c in cell.get("choices", [])))
                    for s in cell.get("subjects", []):
                        if norm(s) not in subject_keys:
                            err(f"{uid}/{unit.get('name')}: 카탈로그에 없는 과목 '{s}'")
                            continue
                        if not raw and not raw_choices:
                            continue
                        # 과목명은 반드시 그 칸의 원문 안에 있어야 한다(지어낸 과목 차단).
                        if norm(s) in raw or norm(s) in raw_choices:
                            continue
                        alias_hit = any(
                            norm(s) == norm(target) and norm(source) in raw
                            for source, target in ALIASES.items()
                        )
                        if not alias_hit:
                            err(f"{uid}/{unit.get('name')}: 원문에 없는 과목 '{s}' (원문: {cell.get('text')})")
                    for a in cell.get("areas", []):
                        if a not in AREAS:
                            err(f"{uid}/{unit.get('name')}: 알 수 없는 교과군 '{a}'")
                    for ch in cell.get("choices", []):
                        if not ch.get("from") or ch.get("pick", 0) < 1:
                            err(f"{uid}/{unit.get('name')}: 잘못된 택일 조건 {ch}")
                        for s in ch.get("from", []):
                            if norm(s) not in subject_keys:
                                err(f"{uid}/{unit.get('name')}: 택일 과목 '{s}' 미확인")
                    if cell.get("subjects") or cell.get("choices"):
                        with_subjects += 1
                    if (
                        cell.get("subjects")
                        or cell.get("choices")
                        or cell.get("areas")
                        or (cell.get("text") or "").strip()
                    ):
                        with_data += 1
                    if cell.get("subjects") or cell.get("choices"):
                        break
            coverage["unitsWithSubjects"] += with_subjects
            if u.get("status") in ("official", "official-direct") and with_data == 0:
                err(f"{uid}: 공식 자료인데 내용이 비어 있습니다")
            if u.get("status") in ("official", "official-direct") and with_subjects == 0:
                warn(f"{uid}: 과목명 없이 교과(군)·서술로만 안내")
            if u.get("status") == "unverified" and u.get("units"):
                warn(f"{uid}: 미확인인데 모집단위가 있습니다")

    meta = json.loads(META.read_text(encoding="utf-8"))
    merged = json.loads(UNIVERSITIES.read_text(encoding="utf-8"))
    for key, value in coverage.items():
        if meta["coverage"][key] != value:
            err(f"meta.coverage.{key}={meta['coverage'][key]} 인데 실제 {value}")
        if merged["coverage"][key] != value:
            err(f"universities.coverage.{key} 불일치")
    if merged["dataVersion"] != meta["dataVersion"]:
        err("universities.json 과 meta.json 의 dataVersion 이 다릅니다")
    if merged["lastUpdated"] != meta["lastUpdated"]:
        err("lastUpdated 불일치")
    if meta["coverage"]["byStatus"] != by_status:
        err(f"byStatus 불일치 {meta['coverage']['byStatus']} != {by_status}")
    if "2030" not in meta["notice"]:
        err("meta.notice 에 2030 대입 안내가 없습니다")

    print(f"대학 {coverage['universities']}곳 · 모집단위 {coverage['units']}개 "
          f"· 과목 있는 모집단위 {coverage['unitsWithSubjects']}개 · 마일스톤 {total_items}개")
    if verbose:
        for w in warnings:
            print("  warn:", w)
    if errors:
        print(f"\n실패 {len(errors)}건:")
        for e in errors[:40]:
            print("  -", e)
        if len(errors) > 40:
            print(f"  ... 외 {len(errors) - 40}건")
        return 1
    print("검증 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
