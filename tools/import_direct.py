#!/usr/bin/env python3
"""대학 입학처 원문으로 직접 넣는 대학 — 대교협 취합본(45곳)에 없는 곳.

취합본에 실린 대학은 tools/import_kcue.py 가 만든다. 이 파일은 그 밖의 대학 중
  (1) 입학처가 직접 낸 자료를 확인해 과목까지 옮길 수 있었던 곳 (status: official-direct)
  (2) 대학이 "별도 지정 없음"을 공식 자료로 밝힌 곳 (status: no_spec)
  (3) 이 앱이 아직 자료를 확인하지 못한 곳 (status: unverified) — 과목을 지어내지 않는다
으로 나눠 넣는다.

원문을 확인하지 않은 대학의 과목 칸은 비워 둔다. 화면에서도 '자료 미확인'으로 따로 보여 준다.

사용법: python3 tools/import_direct.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_VERSION = "2028.1"
TODAY = date(2026, 12, 8).isoformat()

SOURCES = {
    "yonsei-2028": {
        "id": "yonsei-2028",
        "type": "official-direct",
        "title": "2028학년도 연세대학교 전공연계과목 선택 가이드라인 안내",
        "publisher": "연세대학교 입학처",
        "publishedAt": "2026-04-30",
        "retrievedAt": TODAY,
        "url": "https://www2.yonsei.ac.kr/entrance/plan/2028_guide.pdf",
        "note": "인문계열은 전공연계과목을 지정하지 않고, 자연·의치약 계열은 수학 진로선택(기하·미적분Ⅱ)과 "
        "과학 일반선택·진로선택(3과목 이상)을 권장한다. 대학이 '권장' 한 단계로만 표기했다.",
    },
    "kcue-booklet": {
        "id": "kcue-booklet",
        "type": "official-aggregate",
        "title": "2028 모집단위별 반영과목 및 대학별 권장과목 자료집",
        "publisher": "한국대학교육협의회 대입정보포털 어디가",
        "publishedAt": "2025-12-18",
        "basisDate": "2025-09-30",
        "retrievedAt": TODAY,
        "url": "https://www.adiga.kr/uct/ces/archiveView.do?menuId=PCUCTCES1000&prtlBbsId=26239",
        "note": "자료집이 밝힌 '2028학년도 모집단위별 권장 이수과목 미지정 대학' 목록"
        "(건양대·삼육대·상지대·서강대·성균관대·위덕대·한성대)을 근거로 서강대·성균관대를 "
        "'별도 지정 없음'으로 넣었다.",
    },
}

# 연세대: PDF 3쪽 <모집단위별 전공연계과목> 표를 그대로 옮겼다.
YONSEI_INHUMAN = [
    ("문과대학", "전 모집단위"),
    ("상경대학", "전 모집단위"),
    ("경영대학", "전 모집단위"),
    ("신과대학", "전 모집단위"),
    ("사회과학대학", "전 모집단위"),
    ("음악대학", "전 모집단위"),
    ("생활과학대학", "전 모집단위"),
    ("교육과학대학", "전 모집단위"),
    ("글로벌인재대학", "전 모집단위"),
    ("간호대학", "전 모집단위"),
    ("언더우드국제대학", "언더우드학부(인문·사회)"),
    ("언더우드국제대학", "아시아학전공"),
    ("언더우드국제대학", "융합인문사회과학부(HASS)"),
    ("진리자유학부", "진리자유학부(인문)"),
]

# (단과대학, 모집단위, 과학 일반선택, 특이조건)
YONSEI_NATURAL = [
    ("이과대학", "수학과", "자율선택", ""),
    ("이과대학", "물리학과", "물리학", ""),
    ("이과대학", "화학과", "화학", ""),
    ("이과대학", "지구시스템과학과", "지구과학", ""),
    ("이과대학", "천문우주학과", "지구과학", ""),
    ("이과대학", "대기과학과", "지구과학", ""),
    ("공과대학", "화공생명공학부", "화학", ""),
    ("공과대학", "전기전자공학부", "물리학", ""),
    ("공과대학", "건축공학과", "자율선택", ""),
    ("공과대학", "도시공학과", "자율선택", ""),
    ("공과대학", "사회환경시스템공학부", "자율선택", ""),
    ("공과대학", "기계공학부", "물리학", ""),
    ("공과대학", "신소재공학부", "화학", ""),
    ("공과대학", "산업공학과", "자율선택", ""),
    ("공과대학", "시스템반도체공학과", "물리학", ""),
    ("공과대학", "디스플레이융합공학과", "물리학", ""),
    ("생명시스템대학", "생명과학부", "생명과학", ""),
    ("생명시스템대학", "시스템생물학과", "생명과학", ""),
    ("생명시스템대학", "생화학과", "생명과학", ""),
    ("생명시스템대학", "생명공학과", "생명과학", ""),
    ("인공지능융합대학", "컴퓨터과학과", "자율선택", ""),
    ("인공지능융합대학", "인공지능학과", "자율선택", ""),
    ("인공지능융합대학", "인공지능시스템학과", "자율선택", ""),
    ("인공지능융합대학", "IT융합공학전공", "자율선택", ""),
    ("인공지능융합대학", "지능형반도체전공", "자율선택", ""),
    ("인공지능융합대학", "모빌리티시스템전공", "자율선택", ""),
    ("언더우드국제대학", "언더우드학부(생명과학공학)", "자율선택", ""),
    ("언더우드국제대학", "융합과학공학부(ISE)", "자율선택", ""),
    ("진리자유학부", "진리자유학부(자연)", "자율선택", ""),
    ("의과대학", "의예과", "생명과학", ""),
    ("치과대학", "치의예과", "물리학, 화학, 생명과학 中 택 1", "choice"),
    ("약학대학", "약학과", "생명과학 또는 화학", "choice"),
    ("약학대학", "첨단약과학과", "생명과학 또는 화학", "choice"),
]

SCIENCE_3 = "과학 진로선택 과목 3과목 이상 권장(일반선택과목 간 위계 고려)"
YONSEI_NOTE = "수학 진로선택: 기하, 미적분Ⅱ 이수 권장"


def _slug(text: str) -> str:
    import re

    return re.sub(r"[^0-9A-Za-z가-힣]+", "-", text).strip("-").lower() or "x"


def _parsed(subjects=None, areas=None, choices=None, text="") -> dict:
    return {
        "subjects": subjects or [],
        "areas": areas or [],
        "choices": choices or [],
        "other": [],
        "text": text,
    }


def yonsei() -> dict:
    units = []
    for college, name in YONSEI_INHUMAN:
        units.append(
            {
                "id": f"yonsei-{_slug(college)}-{_slug(name)}",
                "college": "" if college == "진리자유학부" else college,
                "name": name,
                "kind": "no_spec",
                "core": _parsed(),
                "recommended": _parsed(),
                "note": "전공연계과목 미제시 — 자신의 진로와 적성에 따라 과목 선택 및 이수 권장",
            }
        )
    for college, name, sci, kind in YONSEI_NATURAL:
        if sci == "자율선택":
            rec = _parsed(text="자율선택(물리학, 화학, 생명과학, 지구과학 중)")
            note = f"{YONSEI_NOTE} · 과학 일반선택은 물리학·화학·생명과학·지구과학 중 자율 선택 · {SCIENCE_3}"
        elif kind == "choice":
            froms = [s.strip() for s in sci.replace("또는", ",").replace("中 택 1", "").split(",") if s.strip()]
            rec = _parsed(choices=[{"pick": 1, "from": froms}], text=sci)
            note = f"{YONSEI_NOTE} · {SCIENCE_3}"
        else:
            rec = _parsed(subjects=[sci], text=sci)
            note = f"{YONSEI_NOTE} · {SCIENCE_3}"
        # 연세대는 '권장' 한 단계로만 표기하므로 핵심 칸을 비우고 모두 권장에 담는다.
        rec = dict(rec)
        rec["subjects"] = ["기하", "미적분Ⅱ"] + rec.get("subjects", [])
        rec["text"] = (rec.get("text") or "") + " / 기하, 미적분Ⅱ"
        units.append(
            {
                "id": f"yonsei-{_slug(college)}-{_slug(name)}",
                "college": college,
                "name": name,
                "kind": "specified",
                "core": _parsed(),
                "recommended": rec,
                "note": note + " · 연세대는 '권장' 한 단계로만 표기",
            }
        )
    return {
        "id": "yonsei",
        "name": "연세대학교",
        "short": "연세대",
        "area": "서울",
        "kcueRegion": "수도권",
        "region": "01-capital",
        "sourceId": "yonsei-2028",
        "status": "official-direct",
        "statusLabel": "대학 입학처 원문(2026.4)",
        "units": units,
    }


def no_spec(uid: str, name: str, short: str, area: str, region: str, source: str, note: str) -> dict:
    return {
        "id": uid,
        "name": name,
        "short": short,
        "area": area,
        "kcueRegion": "",
        "region": region,
        "sourceId": source,
        "status": "no_spec",
        "statusLabel": "별도 지정 없음(자율 이수)",
        "units": [
            {
                "id": f"{uid}-all",
                "college": "",
                "name": "전 모집단위",
                "kind": "no_spec",
                "core": _parsed(),
                "recommended": _parsed(),
                "note": note,
            }
        ],
    }


def unverified(uid: str, name: str, short: str, area: str, region: str, where: str) -> dict:
    return {
        "id": uid,
        "name": name,
        "short": short,
        "area": area,
        "kcueRegion": "",
        "region": region,
        "sourceId": "",
        "status": "unverified",
        "statusLabel": "자료 미확인",
        "units": [],
        "dataNote": f"2028 권장과목 공개 자료를 이 앱에서 확인하지 못했습니다. {where}",
    }


def build() -> list[dict]:
    out = [yonsei()]
    out.append(
        no_spec(
            "sogang",
            "서강대학교",
            "서강대",
            "서울",
            "01-capital",
            "kcue-booklet",
            "대교협 자료집이 밝힌 '권장 이수과목 미지정 대학'이다. 진로와 적성에 따라 자유롭게 이수하면 된다.",
        )
    )
    out.append(
        no_spec(
            "skku",
            "성균관대학교",
            "성균관대",
            "서울",
            "01-capital",
            "kcue-booklet",
            "대교협 자료집이 밝힌 '권장 이수과목 미지정 대학'이다. 진로와 적성에 따라 자유롭게 이수하면 된다.",
        )
    )

    pending = [
        ("ewha", "이화여자대학교", "이화여대", "서울", "01-capital", "입학처가 「2028학년도 대입전형 권장 이수과목 안내」(2026.4.30)를 공개했습니다. 원문 PDF를 확인하세요."),
        ("sookmyung", "숙명여자대학교", "숙명여대", "서울", "01-capital", "입학처가 「학과탐색 가이드 선택교과맵」(2025.7.29)을 공개했습니다. 원문을 확인하세요."),
        ("hongik", "홍익대학교", "홍익대", "서울", "01-capital", "계열·모집단위별 권장과목 안내가 따로 공지되지 않은 것으로 보도되었습니다(2026.10). 입학처에서 확인하세요."),
        ("sejong", "세종대학교", "세종대", "서울", "01-capital", "계열·모집단위별 권장과목 안내가 따로 공지되지 않은 것으로 보도되었습니다(2026.10). 입학처에서 확인하세요."),
        ("hufs", "한국외국어대학교", "한국외대", "서울", "01-capital", "계열·모집단위별 권장과목 안내가 따로 공지되지 않은 것으로 보도되었습니다(2026.10). 입학처에서 확인하세요."),
        ("snu-etc", "서울여자대학교", "서울여대", "서울", "01-capital", "입학처 공지를 확인하세요."),
        ("jeju", "제주대학교", "제주대", "제주", "06-jeju-tech", "입학처 공지를 확인하세요."),
        ("kaist", "한국과학기술원(KAIST)", "KAIST", "대전", "06-jeju-tech", "입학처 공지를 확인하세요."),
        ("gist", "광주과학기술원(GIST)", "GIST", "광주", "06-jeju-tech", "입학처 공지를 확인하세요."),
        ("dgist", "대구경북과학기술원(DGIST)", "DGIST", "대구", "06-jeju-tech", "입학처 공지를 확인하세요."),
        ("unist", "울산과학기술원(UNIST)", "UNIST", "울산", "06-jeju-tech", "입학처 공지를 확인하세요."),
        ("gwnu", "경상국립대학교", "경상국립대", "경남", "05-yeongnam", "입학처 공지를 확인하세요."),
        ("pknu", "부경대학교", "부경대", "부산", "05-yeongnam", "입학처 공지를 확인하세요."),
        ("inu", "인천대학교", "인천대", "인천", "01-capital", "입학처 공지를 확인하세요."),
    ]
    for uid, name, short, area, region, where in pending:
        out.append(unverified(uid, name, short, area, region, where))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    entries = build()
    by_region: dict[str, list[dict]] = {}
    for e in entries:
        by_region.setdefault(e["region"], []).append(e)

    for region, items in by_region.items():
        path = ROOT / "data" / "regions" / f"{region}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        incoming_ids = {e["id"] for e in entries}
        keep = [u for u in data["universities"] if u["id"] not in incoming_ids]
        data["universities"] = keep + items
        data["universities"].sort(key=lambda u: u.get("name", ""))
        data["dataVersion"] = DATA_VERSION
        data["lastUpdated"] = TODAY
        if args.dry_run:
            print(f"[dry-run] {path.name}: {len(keep)} + {len(items)}")
            continue
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {path.name}: 대학 {len(data['universities'])}곳")

    if not args.dry_run:
        src_path = ROOT / "data" / "sources.json"
        sources = json.loads(src_path.read_text(encoding="utf-8"))
        existing = {s["id"]: s for s in sources["sources"]}
        existing.update(SOURCES)
        sources["sources"] = list(existing.values())
        sources["lastUpdated"] = TODAY
        src_path.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("wrote data/sources.json")


if __name__ == "__main__":
    main()
