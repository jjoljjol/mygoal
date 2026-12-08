#!/usr/bin/env python3
"""data/regions/*.json + data/curriculum.json + data/milestones.json → 배포용 묶음

  data/universities.json  앱이 읽는 통합 데이터 (권역·대학·모집단위 + 출처)
  data/meta.json          데이터 기준일·버전·커버리지 (화면 상단 표시용)

권역 파일이 원본이다. 대학을 추가할 때는 권역 파일에 넣고 이 스크립트를 다시 돌린다.
(손으로 universities.json 을 고치지 않는다 — 다음 실행에 덮어써진다.)

사용법: python3 tools/build_data.py
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGION_DIR = ROOT / "data" / "regions"
OUT = ROOT / "data" / "universities.json"
META = ROOT / "data" / "meta.json"
CURRICULUM = ROOT / "data" / "curriculum.json"
MILESTONES = ROOT / "data" / "milestones.json"
SOURCES = ROOT / "data" / "sources.json"

STATUS_LABELS = {
    "official": "대교협 2028 취합본 수록",
    "official-direct": "대학 입학처 원문",
    "no_spec": "별도 지정 없음(자율 이수)",
    "unverified": "자료 미확인",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def unit_stats(units: list[dict]) -> dict:
    with_subjects = 0
    for u in units:
        core, rec = u.get("core", {}), u.get("recommended", {})
        if core.get("subjects") or rec.get("subjects") or core.get("choices") or rec.get("choices"):
            with_subjects += 1
    return {"units": len(units), "unitsWithSubjects": with_subjects}


def build() -> tuple[dict, dict]:
    sources = load(SOURCES)
    regions = []
    all_subjects: set[str] = set()
    counts = {"universities": 0, "units": 0, "unitsWithSubjects": 0}

    for path in sorted(REGION_DIR.glob("*.json")):
        region = load(path)
        if region["region"] != path.stem:
            raise SystemExit(f"{path.name}: region 값이 파일명과 다릅니다")
        universities = []
        for u in region["universities"]:
            stats = unit_stats(u.get("units", []))
            counts["universities"] += 1
            counts["units"] += stats["units"]
            counts["unitsWithSubjects"] += stats["unitsWithSubjects"]
            for unit in u.get("units", []):
                for key in ("core", "recommended"):
                    for s in unit.get(key, {}).get("subjects", []):
                        all_subjects.add(s)
            universities.append({**u, "stats": stats})
        universities.sort(key=lambda x: x.get("name", ""))
        regions.append(
            {
                "id": region["region"],
                "name": region["regionName"],
                "areas": region.get("areas", []),
                "universityCount": len(universities),
                "unitCount": sum(u["stats"]["units"] for u in universities),
                "universities": universities,
            }
        )

    curriculum = load(CURRICULUM)
    milestones = load(MILESTONES)
    versions = {r["dataVersion"] for r in (load(p) for p in REGION_DIR.glob("*.json"))}
    if len(versions) != 1:
        raise SystemExit(f"권역 파일의 dataVersion 이 서로 다릅니다: {sorted(versions)}")
    data_version = versions.pop()
    last_updated = max(
        load(p)["lastUpdated"] for p in REGION_DIR.glob("*.json")
    )

    merged = {
        "schemaVersion": "1.0",
        "dataVersion": data_version,
        "lastUpdated": last_updated,
        "curriculum": curriculum["curriculum"],
        "bands": {
            "current": "2028학년도 대학별 공식 권장과목 (2029 대입 동일 체제)",
            "next": "2027년 고1(2030 대입)은 2030 시행계획 공표 시 업데이트",
        },
        "coverage": {
            **counts,
            "regions": len(regions),
            "byStatus": {},
            "subjectsNamed": len(all_subjects),
        },
        "sources": sources["sources"],
        "regions": regions,
        "milestones": milestones,
    }
    by_status: dict[str, int] = {}
    for r in regions:
        for u in r["universities"]:
            by_status[u["status"]] = by_status.get(u["status"], 0) + 1
    merged["coverage"]["byStatus"] = by_status

    meta = {
        "schemaVersion": "1.0",
        "dataVersion": data_version,
        "lastUpdated": last_updated,
        "builtAt": date.today().isoformat(),
        "bands": merged["bands"],
        "coverage": merged["coverage"],
        "notice": "현재 공개 기준: 2028학년도 대학별 공식 권장과목(2029 동일 체제) · "
        "2027 고1(2030 대입)은 2030 시행계획 공표 시 업데이트",
        "statusLabels": STATUS_LABELS,
        "updateHowTo": {
            "newUniversity": "tools/merge_data.py --file <patch.json> --check  →  --write",
            "officialXlsx": "새 대교협 취합본을 data/sources/ 에 넣고 tools/import_kcue.py",
            "rebuild": "python3 tools/build_data.py && python3 tools/validate_data.py",
        },
    }
    return merged, meta


def main() -> None:
    merged, meta = build()
    OUT.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        f"wrote {OUT.relative_to(ROOT)} · 대학 {meta['coverage']['universities']}곳 · "
        f"모집단위 {meta['coverage']['units']}개 · v{meta['dataVersion']} ({meta['lastUpdated']})"
    )


if __name__ == "__main__":
    main()
