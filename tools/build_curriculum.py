#!/usr/bin/env python3
"""2022 개정 교육과정 보통교과 과목 카탈로그를 만든다.

입력: tools/hscredit_subjects_raw.json
  고교학점제 공식 홈페이지(교육부) 「과목별 상세안내」 표를 그대로 옮겨 적은 것.
  열: 교과유형 | 교과군 | 과목명 | 성적산출 | 수능 출제여부 | 안내서 | 안내영상
  출처: https://www.hscredit.kr/curriculum/subjectInfo  (2026-12-08 확인)

출력: data/curriculum.json
  - 보통교과(공통/일반선택/진로선택/융합선택)만 담는다. 전문교과는 이 앱의 범위가 아니다.
  - 과목명은 원문 표기를 그대로 두고, 공백을 지운 `key` 를 함께 넣어 대학 권장과목 표기와
    대조할 때 쓴다(대학 자료는 "스포츠과학"/"스포츠 과학"처럼 띄어쓰기가 제각각이다).

사용법: python3 tools/build_curriculum.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "hscredit_subjects_raw.json"
OUT = ROOT / "data" / "curriculum.json"

TYPES = ["공통", "일반선택", "진로선택", "융합선택"]
AREAS = [
    "국어",
    "수학",
    "영어",
    "사회(역사/도덕 포함)",
    "과학",
    "체육",
    "예술",
    "기술·가정/정보",
    "제2외국어/한문",
    "교양",
]

SOURCE = {
    "name": "고교학점제 공식 홈페이지 · 과목별 상세안내",
    "publisher": "교육부 (「2022 개정 고등학교 과목 안내서」 기준)",
    "url": "https://www.hscredit.kr/curriculum/subjectInfo",
    "retrievedAt": "2026-12-08",
    "note": "교과유형·교과군·성적산출·수능 출제여부를 표 그대로 옮겼다.",
}

# 성적 산출 표기를 짧은 코드로 정규화한다.
GRADE_CODES = [
    ("성취평가(A~E) · 석차 미산출", "성취평가 A~E · 석차 미산출"),
    ("성취도(A·B·C) · 석차 미산출", "성취도 A·B·C · 석차 미산출"),
    ("이수(P) · 석차 미산출", "이수 P · 석차 미산출"),
    ("성취평가(A~E) + 석차 5등급", "성취평가 A~E + 석차 5등급"),
    ("성취도(A·B·C) + 석차 3등급", "성취도 A·B·C + 석차 3등급"),
]


def key_of(name: str) -> str:
    """과목명 대조용 키: 공백·가운뎃점 제거, 로마숫자 Ⅰ/Ⅱ 통일."""
    s = name.strip()
    s = s.replace("Ⅰ", "1").replace("Ⅱ", "2").replace("Ⅲ", "3")
    s = s.replace("I", "1").replace("II", "2") if re.fullmatch(r"[A-Za-z0-9 ]+", s) else s
    return re.sub(r"[\s·・]", "", s)


def build() -> dict:
    rows = json.loads(RAW.read_text(encoding="utf-8"))
    header = rows[0]
    assert header[:5] == ["교과유형", "교과군 분류", "과목명", "성적산출", "수능 출제여부"], header

    subjects = []
    for row in rows[1:]:
        etype, area, name, grade, csat = row[0], row[1], row[2], row[3], row[4]
        if etype not in TYPES:
            continue
        grade_label = next((label for raw, label in GRADE_CODES if raw == grade), grade)
        subjects.append(
            {
                "name": name,
                "key": key_of(name),
                "type": etype,
                "area": area,
                "grade": grade_label,
                "ranked": "석차" in grade_label and "미산출" not in grade_label,
                "csat": {"○ 출제": "출제", "×": "미출제", "선택": "선택과목", "−": "해당없음"}.get(csat, csat),
            }
        )

    # 무결성: 교과군·유형이 정해진 목록 안에 있어야 한다.
    bad_area = {s["area"] for s in subjects} - set(AREAS)
    bad_type = {s["type"] for s in subjects} - set(TYPES)
    assert not bad_area, bad_area
    assert not bad_type, bad_type
    names = [s["name"] for s in subjects]
    assert len(names) == len(set(names)), "과목명 중복"

    # 사회·과학 융합선택 9과목은 석차등급을 산출하지 않는다(2028 대입 개편 확정안).
    no_rank = sorted(
        s["name"] for s in subjects if s["type"] == "융합선택" and s["area"] in ("사회(역사/도덕 포함)", "과학")
    )
    assert len(no_rank) == 9, no_rank

    counts = {}
    for t in TYPES:
        counts[t] = sum(1 for s in subjects if s["type"] == t)

    return {
        "schemaVersion": "1.0",
        "curriculum": "2022 개정 교육과정 보통교과",
        "source": SOURCE,
        "counts": {"total": len(subjects), **counts},
        "areas": AREAS,
        "types": {
            "공통": "기초 소양과 기본 학력을 위한 공통 과목 (1학년 중심)",
            "일반선택": "학문별 주요 내용을 다루는 선택 과목",
            "진로선택": "진로·심화 탐구를 위한 선택 과목",
            "융합선택": "교과 융합·실생활 응용 선택 과목",
        },
        "gradeScale": {
            "type": "5등급 상대평가 + 성취평가(A~E) 병기",
            "percent": [10, 24, 32, 24, 10],
            "cumulative": [10, 34, 66, 90, 100],
            "noRank": {
                "subjects": no_rank,
                "rule": "사회·과학 교과의 융합선택 9과목은 성취평가(A~E)만 산출하고 석차등급을 내지 않는다.",
                "source": "2028 대학입시제도 개편 확정안(2023.12.27), 고교학점제 공식 홈페이지",
            },
        },
        "subjects": subjects,
    }


def main() -> None:
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} · {data['counts']}")


if __name__ == "__main__":
    main()
