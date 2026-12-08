#!/usr/bin/env python3
"""대교협 「2028학년도 권역별 대학별 권장과목(반영과목)」 엑셀 → data/regions/*.json

원본: data/sources/2028-kcue-regional-recommended-subjects.xlsx
  대입정보포털 어디가 대입정보자료실, 「2028학년도 권역별 대학별 권장과목(반영과목)」
  https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26634
  (2026-02-20 공개 · 2025.9.30 어디가 탑재 대학 발표자료를 요약·정리한 취합본)

엑셀 구조 (Sheet1, 5행부터 데이터)
  A 권역 | B 지역 | C 대학명 | D 계열/단과대 | E 모집단위(학과) | F 핵심과목 | G 권장과목 | H 비고

이 스크립트는 sourceId 가 `kcue-2028` 인 대학만 다시 만든다. 다른 출처로 손으로 넣은
대학(예: 대학 입학처 원문)은 건드리지 않는다. 그래서 새 판이 나와도 추가 데이터가 살아남는다.

사용법:
  python3 tools/import_kcue.py            # region 파일 갱신
  python3 tools/import_kcue.py --dry-run  # 무엇이 바뀔지만 출력
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import OrderedDict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_subjects import Lexicon, parse_cell  # noqa: E402
from xlsx_read import read_sheet  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOURCE_XLSX = ROOT / "data" / "sources" / "2028-kcue-regional-recommended-subjects.xlsx"
SOURCES = ROOT / "data" / "sources.json"
DATA_VERSION = "2028.1"
LAST_UPDATED = date(2026, 12, 8).isoformat()

# 대학명 표기: 엑셀의 줄임말 → 정식 명칭. (사실 확인: 각 대학 정식 명칭)
UNIVERSITIES = {
    "가톨릭대": ("catholic", "가톨릭대학교", "가톨릭대"),
    "건국대": ("konkuk", "건국대학교", "건국대"),
    "건국대 (글로컬)": ("konkuk-global", "건국대학교(글로컬)", "건국대(글로컬)"),
    "경기대": ("kyonggi", "경기대학교", "경기대"),
    "경북대": ("knu", "경북대학교", "경북대"),
    "경성대학교": ("ks.ac.kr" if False else "kyungsung", "경성대학교", "경성대"),
    "경희대": ("khu", "경희대학교", "경희대"),
    "고려대": ("korea", "고려대학교", "고려대"),
    "광운대": ("kw", "광운대학교", "광운대"),
    "광주교육대": ("gjnue", "광주교육대학교", "광주교대"),
    "국립한밭대": ("hanbat", "국립한밭대학교", "한밭대"),
    "국민대": ("kookmin", "국민대학교", "국민대"),
    "덕성여대": ("duksung", "덕성여자대학교", "덕성여대"),
    "동국대": ("dongguk", "동국대학교", "동국대"),
    "동아대": ("donga", "동아대학교", "동아대"),
    "단국대": ("dankook", "단국대학교", "단국대"),
    "단국대 (천안)": ("dankook-cheonan", "단국대학교(천안)", "단국대(천안)"),
    "대전가톨릭대": ("dcatholic", "대전가톨릭대학교", "대전가톨릭대"),
    "부산대": ("pusan", "부산대학교", "부산대"),
    "서울과기대": ("seoultech", "서울과학기술대학교", "서울과기대"),
    "서울대": ("snu", "서울대학교", "서울대"),
    "서울시립대": ("uos", "서울시립대학교", "서울시립대"),
    "성결대": ("sungkyul", "성결대학교", "성결대"),
    "숭실대": ("soongsil", "숭실대학교", "숭실대"),
    "아주대": ("ajou", "아주대학교", "아주대"),
    "영남대": ("yeungnam", "영남대학교", "영남대"),
    "원광대": ("wonkwang", "원광대학교", "원광대"),
    "인하대": ("inha", "인하대학교", "인하대"),
    "전남대 (광주)": ("jnu", "전남대학교(광주)", "전남대(광주)"),
    "전남대 (여수)": ("jnu-yeosu", "전남대학교(여수)", "전남대(여수)"),
    "전북대": ("jbnu", "전북대학교", "전북대"),
    "전주대": ("jj", "전주대학교", "전주대"),
    "조선대": ("chosun", "조선대학교", "조선대"),
    "중앙대": ("cau", "중앙대학교", "중앙대"),
    "진주교육대": ("cue", "진주교육대학교", "진주교대"),
    "충남대": ("cnu", "충남대학교", "충남대"),
    "충북대": ("cbnu", "충북대학교", "충북대"),
    "한국기술교육대": ("koreatech", "한국기술교육대학교", "한기대"),
    "한국체대": ("knsu", "한국체육대학교", "한국체대"),
    "한국항공대": ("kau", "한국항공대학교", "항공대"),
    "한라대": ("halla", "한라대학교", "한라대"),
    "한양대": ("hanyang", "한양대학교", "한양대"),
    "한양대(ERICA)": ("hanyang-erica", "한양대학교(ERICA)", "한양대 ERICA"),
    "협성대": ("hyupsung", "협성대학교", "협성대"),
    "강원대 (춘천)": ("kangwon", "강원대학교(춘천)", "강원대(춘천)"),
    "강원대 (삼척·도계)": ("kangwon-samcheok", "강원대학교(삼척·도계)", "강원대(삼척)"),
    "POSTECH": ("postech", "포스텍(POSTECH)", "POSTECH"),
}

# 지역(엑셀 B열) → region 파일
REGION_OF_AREA = {
    "서울": "01-capital",
    "경기": "01-capital",
    "인천": "01-capital",
    "대전": "02-chungcheong",
    "충남": "02-chungcheong",
    "충북": "02-chungcheong",
    "세종": "02-chungcheong",
    "강원": "03-gangwon",
    "광주": "04-honam",
    "전남": "04-honam",
    "전북": "04-honam",
    "부산": "05-yeongnam",
    "대구": "05-yeongnam",
    "경북": "05-yeongnam",
    "경남": "05-yeongnam",
    "울산": "05-yeongnam",
    "제주": "06-jeju-tech",
}

REGIONS = OrderedDict(
    [
        ("01-capital", ("수도권", ["서울", "경기", "인천"])),
        ("02-chungcheong", ("충청", ["대전", "세종", "충남", "충북"])),
        ("03-gangwon", ("강원", ["강원"])),
        ("04-honam", ("호남", ["광주", "전남", "전북"])),
        ("05-yeongnam", ("영남", ["부산", "대구", "경북", "경남", "울산"])),
        ("06-jeju-tech", ("제주·과기원", ["제주"])),
    ]
)

SOURCE_ID = "kcue-2028"
SOURCE_RECORD = {
    "id": SOURCE_ID,
    "type": "official-aggregate",
    "title": "2028학년도 권역별 대학별 권장과목(반영과목)",
    "publisher": "한국대학교육협의회 대입정보포털 어디가",
    "publishedAt": "2026-02-20",
    "basisDate": "2025-09-30",
    "retrievedAt": LAST_UPDATED,
    "url": "https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26634",
    "file": "data/sources/2028-kcue-regional-recommended-subjects.xlsx",
    "note": "각 대학이 2025.9.30. 어디가에 탑재한 2028학년도 모집단위별 반영과목 발표자료를 "
    "대교협이 요약·정리한 취합본. 필수 이수 기준이 아니라 진로·전공 탐색용 참고자료다.",
    "termScope": {
        "핵심과목": "필수적 이수를 권장하는 과목 (취합본 공통 범례)",
        "권장과목": "가급적 이수를 권장하는 과목 (취합본 공통 범례)",
    },
}


def slug(text: str) -> str:
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "-", text).strip("-").lower()
    return s or "x"


NO_SPEC_HINT = re.compile(r"진로\s*및\s*적성|적성과\s*진로|자율적?으로?\s*선택|미제시|계열\s*구분\s*없이")


def _empty(parsed: dict) -> bool:
    return not (parsed["subjects"] or parsed["areas"] or parsed["choices"])


def _is_no_spec(parsed: dict) -> bool:
    """'자율 이수' 취지의 문장만 있는 칸."""
    if not _empty(parsed):
        return False
    text = " ".join([parsed.get("text", "")] + parsed.get("other", []))
    return bool(NO_SPEC_HINT.search(text))


def read_rows() -> list[dict]:
    rows = read_sheet(SOURCE_XLSX)
    header_ok = rows.get(3, {}).get(1) == "권역"
    if not header_ok:
        raise SystemExit("엑셀 형식이 예상과 다릅니다: 3행 A열이 '권역'이어야 합니다.")
    out = []
    for r in sorted(rows):
        if r < 5:
            continue
        c = rows[r]
        if not c.get(3):
            continue
        out.append(
            {
                "row": r,
                "kcueRegion": c.get(1, ""),
                "area": c.get(2, ""),
                "university": c.get(3, ""),
                "college": c.get(4, ""),
                "unit": c.get(5, ""),
                "core": c.get(6, ""),
                "rec": c.get(7, ""),
                "note": c.get(8, ""),
            }
        )
    return out


def build(verbose: bool = True) -> dict[str, dict]:
    lex = Lexicon()
    rows = read_rows()
    unknown: dict[str, int] = {}
    regions: dict[str, dict] = {}

    for key, (name, areas) in REGIONS.items():
        regions[key] = {
            "schemaVersion": "1.0",
            "region": key,
            "regionName": name,
            "areas": areas,
            "dataVersion": DATA_VERSION,
            "lastUpdated": LAST_UPDATED,
            "universities": [],
        }

    by_univ: OrderedDict[str, dict] = OrderedDict()
    for row in rows:
        raw_name = row["university"]
        if raw_name not in UNIVERSITIES:
            raise SystemExit(f"대학명 매핑이 없습니다: {raw_name}")
        uid, full, short = UNIVERSITIES[raw_name]
        area = row["area"]
        region_key = REGION_OF_AREA.get(area)
        if not region_key:
            raise SystemExit(f"지역 매핑이 없습니다: {area} ({raw_name})")
        u = by_univ.setdefault(
            uid,
            {
                "id": uid,
                "name": full,
                "short": short,
                "sourceName": raw_name,
                "area": area,
                "kcueRegion": row["kcueRegion"],
                "region": region_key,
                "sourceId": SOURCE_ID,
                "status": "official",
                "statusLabel": "대교협 2028 취합본 수록",
                "units": [],
                "unitIndex": {},
            },
        )
        college = row["college"]
        unit = row["unit"]
        if not unit:  # 대학이 계열·학과를 D열 하나에만 적은 경우
            unit, college = college, ""
        # 같은 (단과대, 학과)라도 대학이 다른 기준으로 두 번 실은 경우(예: 서울대 생활과학대학)는
        # 한 칸에 합치지 않고 별도 모집단위로 남긴다. 내용이 같은 행만 하나로 묶는다.
        key = (college, unit, (row["core"] or "").strip(), (row["rec"] or "").strip(), (row["note"] or "").strip())
        target = u["unitIndex"].get(key)
        if target is None:
            parsed_core = parse_cell(row["core"], lex)
            parsed_rec = parse_cell(row["rec"], lex)
            for parsed in (parsed_core, parsed_rec):
                if parsed:
                    for token in parsed["other"]:
                        unknown[token] = unknown.get(token, 0) + 1
            target = {
                "id": f"{uid}-{slug(college)}-{slug(unit)}",
                "college": college,
                "name": unit,
                "kind": "specified",
                "core": parsed_core or {"subjects": [], "areas": [], "choices": [], "other": [], "text": ""},
                "recommended": parsed_rec
                or {"subjects": [], "areas": [], "choices": [], "other": [], "text": ""},
                "note": row["note"] if row["note"] not in ("-",) else "",
                "sourceRows": [row["row"]],
            }
            if (
                _empty(target["core"])
                and _empty(target["recommended"])
                and (_is_no_spec(target["core"]) or _is_no_spec(target["recommended"]))
            ):
                target["kind"] = "no_spec"
            u["units"].append(target)
            u["unitIndex"][key] = target
        else:
            target["sourceRows"].append(row["row"])
            if row["note"] and row["note"] != "-" and row["note"] not in target["note"]:
                target["note"] = (target["note"] + " / " + row["note"]).strip(" /")

    for u in by_univ.values():
        u.pop("unitIndex", None)
        # 정렬: 엑셀 등장 순서를 유지하되 id 중복을 막는다.
        seen = set()
        for unit in u["units"]:
            base = unit["id"]
            n = 2
            while unit["id"] in seen:
                unit["id"] = f"{base}-{n}"
                n += 1
            seen.add(unit["id"])
        regions[u["region"]]["universities"].append(u)

    if verbose:
        total_units = sum(len(u["units"]) for u in by_univ.values())
        print(f"대학 {len(by_univ)}곳 · 모집단위 {total_units}개")
        for key, region in regions.items():
            us = region["universities"]
            print(f"  {region['regionName']:8s} {len(us):2d}곳 · {sum(len(u['units']) for u in us):4d} 모집단위")
        if unknown:
            print("\n사전에 없어 '기타 표기'로 남긴 토큰:")
            for token, n in sorted(unknown.items(), key=lambda kv: -kv[1]):
                print(f"  {n:3d}  {token}")
    return regions


def write(regions: dict, dry_run: bool = False) -> None:
    for key, region in regions.items():
        path = ROOT / "data" / "regions" / f"{key}.json"
        incoming = region["universities"]
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            keep = [u for u in old.get("universities", []) if u.get("sourceId") != SOURCE_ID]
        else:
            keep = []
        region["universities"] = keep + incoming
        region["universities"].sort(key=lambda u: u.get("name", ""))
        if dry_run:
            print(f"[dry-run] {path.relative_to(ROOT)} ← {len(incoming)}곳 (보존 {len(keep)}곳)")
            continue
        path.write_text(json.dumps(region, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} · 대학 {len(region['universities'])}곳")

    if not dry_run:
        sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {"sources": []}
        sources["dataVersion"] = DATA_VERSION
        sources["lastUpdated"] = LAST_UPDATED
        sources["sources"] = [s for s in sources["sources"] if s.get("id") != SOURCE_ID] + [SOURCE_RECORD]
        SOURCES.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {SOURCES.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    write(build(), dry_run=args.dry_run)


if __name__ == "__main__":
    main()
