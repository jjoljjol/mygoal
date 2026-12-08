#!/usr/bin/env python3
"""대학 입학처 원문으로 직접 넣는 대학 — 대교협 권역 취합본(엑셀 47곳)에 없는 곳.

취합본에 실린 대학은 tools/import_kcue.py 가 만든다. 이 파일은 그 밖의 대학 중
  (1) 입학처가 직접 낸 자료를 확인해 과목까지 옮길 수 있었던 곳 (status: official-direct)
      · 연세대 「2028학년도 전공연계과목 선택 가이드라인」 (2026-04-30)
      · 이화여대 「2028학년도 대입전형 권장 이수과목 안내」 (2026-04-30)
      · 숙명여대 「진로진학을 위한 학과탐색 가이드」 선택교과맵 (2025-07-29)
  (2) 대학이 "별도 지정 없음"을 공식 자료로 밝힌 곳 (status: no_spec)
      · 서강대·성균관대 — 대교협 자료집의 '미지정 대학' 명단
      · 건양대·삼육대·상지대·위덕대·한성대 — 같은 명단 (2026-12 확장 수록)
      · KAIST — 입학처가 2025.9.4. '특정 과목을 핵심·권장·추천 이수과목으로 지정하지 않는다'고 공지
  (3) 이 앱이 아직 자료를 확인하지 못한 곳 (status: unverified) — 과목을 지어내지 않는다
      · 2026-12-09에 각 입학처 공지·2028 시행계획을 확인해 미공개 상태를 dataNote 에 적었다.

원문을 확인하지 않은 대학의 과목 칸은 비워 둔다. 화면에서도 '자료 미확인'으로 따로 보여 준다.

사용법: python3 tools/import_direct.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_VERSION = "2028.1"
TODAY = date(2026, 12, 9).isoformat()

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
    "ewha-2028": {
        "id": "ewha-2028",
        "type": "official-direct",
        "title": "2028학년도 이화여자대학교 대입전형 권장 이수과목 안내",
        "publisher": "이화여자대학교 입학처",
        "publishedAt": "2026-04-30",
        "retrievedAt": TODAY,
        "url": "https://admission.ewha.ac.kr/admission/html/ewharo/noticeView.asp?idx=15317",
        "file": "data/sources/pdfs/ewha-2028.pdf",
        "note": "자연계열 25개 모집단위만 과목을 제시하고 인문계열·예체능 등은 제시하지 않는다. "
        "권장 이수과목은 서류평가를 실시하는 전형에 한해 활용하며, 이수 여부·이수 과목 수에 따른 "
        "정량적 가감점은 없다고 밝혔다. 대학이 '권장' 한 단계로만 표기했다.",
    },
    "sookmyung-2028": {
        "id": "sookmyung-2028",
        "type": "official-direct",
        "title": "진로진학을 위한 학과탐색가이드 — SM 진로·학업 설계 가이드(선택교과맵)",
        "publisher": "숙명여자대학교 입학처",
        "publishedAt": "2025-07-29",
        "retrievedAt": TODAY,
        "url": "https://admission.sookmyung.ac.kr/admission/html/counsel/request.asp",
        "file": "data/sources/pdfs/sookmyung-guide.pdf",
        "note": "2022 개정 교육과정 기준. 대학알리미 표준분류에 따라 41개 학과를 10개 지도(9개 범주)로 나누고, "
        "지도에서 볼드체·밑줄로 표시한 과목을 권장 과목으로 삼았다(원문: 「볼드체 및 밑줄 표시된 과목은 "
        "학과와 관련성이 있어 이수를 권장하는 과목입니다」). 모집단위가 아니라 계열 범주 단위 제시이며, "
        "제시된 과목을 이수하지 않아도 대입 평가에 불이익은 없다고 밝혔다. 과목명은 원문 지도의 교과별 칸을 "
        "따랐고, '그 외 제2외국어'처럼 과목명이 아닌 표기는 과목 목록에서 뺐다.",
    },
    "kaist-2025-policy": {
        "id": "kaist-2025-policy",
        "type": "official-policy",
        "title": "고교학점제 도입에 따른 KAIST 입학전형 평가 정책 안내(특정 과목 미지정)",
        "publisher": "한국과학기술원(KAIST) 입학처",
        "publishedAt": "2025-09-04",
        "retrievedAt": TODAY,
        "url": "https://admission.kaist.ac.kr/",
        "note": "KAIST는 2025.9.4. 공지에서 특정 과목을 핵심·권장·추천 이수과목으로 지정하지 않고, "
        "이에 따른 정량적 평가도 운영하지 않는다고 밝혔다. 지원자가 스스로 선택한 과목과 학습 결과를 "
        "종합적·정성적으로 평가한다. 무학과로 모집해 1학년 말에 학과를 고른다(반도체시스템공학과 제외).",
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
        "file": "data/sources/pdfs/kcue-booklet-2028.pdf",
        "note": "자료집이 밝힌 '2028학년도 모집단위별 권장 이수과목 미지정 대학' 목록"
        "(건양대·삼육대·상지대·서강대·성균관대·위덕대·한성대)을 근거로 서강대·성균관대와 함께 "
        "건양대·삼육대·상지대·위덕대·한성대를 '별도 지정 없음'으로 넣었다.",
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

# 이화여대: PDF 1쪽 <본교 권장 이수과목> 표. 세 묶음의 과목 구성이 서로 다르다.
EWHA_MATH = ["미적분Ⅱ", "기하"]
EWHA_SCI4 = ["물리학", "화학", "생명과학", "지구과학"]
EWHA_SCI3 = ["물리학", "화학", "생명과학"]
EWHA_SCI_DEEP8 = [
    "역학과 에너지",
    "전자기와 양자",
    "물질과 에너지",
    "화학 반응의 세계",
    "세포와 물질대사",
    "생물의 유전",
    "지구시스템과학",
    "행성우주과학",
]
EWHA_SCI_DEEP6 = ["역학과 에너지", "전자기와 양자", "물질과 에너지", "화학 반응의 세계", "세포와 물질대사", "생물의 유전"]
EWHA_SCI_DEEP4 = ["물질과 에너지", "화학 반응의 세계", "세포와 물질대사", "생물의 유전"]

EWHA_GROUPS = [
    (
        "권장과목 묶음 1",
        [
            ("자연과학대학", "수학과"),
            ("자연과학대학", "통계학과"),
            ("공과대학", "건축학과"),
            ("공과대학", "건축도시시스템공학과"),
            ("공과대학", "환경공학과"),
            ("공과대학", "기후에너지시스템공학과"),
            ("신산업융합대학", "식품영양학과"),
            ("신산업융합대학", "융합보건학과"),
            ("사범대학", "과학교육과"),
            ("사범대학", "수학교육과"),
        ],
        (EWHA_SCI4, EWHA_SCI_DEEP8),
    ),
    (
        "권장과목 묶음 2",
        [
            ("자연과학대학", "물리학과"),
            ("자연과학대학", "화학·나노과학과"),
            ("자연과학대학", "생명과학과"),
            ("공과대학", "전자전기공학전공"),
            ("공과대학", "지능형반도체공학전공"),
            ("공과대학", "식품생명공학과"),
            ("공과대학", "화공신소재공학과"),
            ("공과대학", "휴먼기계바이오공학과"),
            ("인공지능대학", "컴퓨터공학과"),
            ("인공지능대학", "사이버보안학과"),
            ("인공지능대학", "인공지능데이터사이언스학부"),
            ("간호대학", "간호학부"),
            ("스크랜튼대학", "뇌·인지과학부"),
        ],
        (EWHA_SCI3, EWHA_SCI_DEEP6),
    ),
    (
        "권장과목 묶음 3",
        [("의과대학", "의예과"), ("약학대학", "약학전공")],
        (["화학", "생명과학"], EWHA_SCI_DEEP4),
    ),
]

# 숙명여대: 선택교과맵 10장. (지도 이름, 학과 목록, {교과: [과목]})
SOOKMYUNG_MAPS = [
    (
        "언어·문학 / 인문학",
        [
            "한국어문학부",
            "역사문화학과",
            "프랑스언어·문화학과",
            "중어중문학부",
            "독일언어·문화학과",
            "일본학과",
            "영어영문학전공",
            "테슬(TESL)전공",
        ],
        {
            "국어": ["화법과 언어", "독서와 작문", "문학", "주제 탐구 독서", "문학과 영상", "독서 토론과 글쓰기", "언어생활 탐구"],
            "수학": ["대수", "확률과 통계"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문", "영미 문학 읽기", "영어 발표와 토론", "실생활 영어 회화", "세계 문화와 영어"],
            "사회": ["세계시민과 지리", "세계사", "사회와 문화", "동아시아 역사 기행", "인문학과 윤리", "국제 관계의 이해"],
            "제2외국어/한문": [
                "독일어", "프랑스어", "중국어", "일본어", "한문",
                "독일어 회화", "프랑스어 회화", "중국어 회화", "일본어 회화",
                "독일어권 문화", "프랑스어권 문화", "중국 문화", "일본 문화",
            ],
            "교양": ["인간과 철학", "인간과 심리"],
        },
    ),
    (
        "사회과학 / 교육 / 법학",
        [
            "문헌정보학과",
            "교육학부",
            "가족자원경영학과",
            "아동복지학부",
            "정치외교학과",
            "행정학과",
            "사회심리학과",
            "법학부",
            "글로벌협력전공",
            "미디어학부",
        ],
        {
            "국어": ["화법과 언어", "독서와 작문", "문학", "주제 탐구 독서", "독서 토론과 글쓰기", "매체 의사소통"],
            "수학": ["대수", "확률과 통계", "실용 통계"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문", "영어 발표와 토론", "실생활 영어 회화", "미디어 영어"],
            "사회": [
                "세계시민과 지리", "세계사", "사회와 문화", "현대사회와 윤리", "정치", "법과 사회",
                "경제", "윤리와 사상", "국제 관계의 이해", "사회문제 탐구",
            ],
            "기술·가정/정보": ["정보", "인공지능 기초", "아동발달과 부모"],
            "제2외국어/한문": ["독일어", "프랑스어", "중국어", "일본어", "한문"],
            "교양": ["인간과 철학", "인간과 심리", "교육의 이해"],
        },
    ),
    (
        "경영·경제",
        [
            "문화관광학전공",
            "르꼬르동블루외식경영전공",
            "홍보광고학과",
            "소비자경제학과",
            "경제학부",
            "경영학부",
            "앙트러프러너십전공",
        ],
        {
            "국어": ["화법과 언어", "독서와 작문", "문학", "주제 탐구 독서", "독서 토론과 글쓰기", "매체 의사소통"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "경제 수학", "실용 통계"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문", "영어 발표와 토론", "실생활 영어 회화", "미디어 영어"],
            "사회": [
                "세계시민과 지리", "세계사", "사회와 문화", "현대사회와 윤리", "법과 사회", "경제",
                "국제 관계의 이해", "사회문제 탐구", "금융과 경제생활", "기후변화와 지속가능한 세계",
            ],
            "기술·가정/정보": ["정보", "데이터 과학", "지식 재산 일반"],
            "제2외국어/한문": ["독일어", "프랑스어", "중국어", "일본어"],
            "교양": ["인간과 심리", "인간과 경제활동"],
        },
    ),
    (
        "화학·생명과학·환경 / 생활과학",
        ["화학과", "생명시스템학부", "식품영양학과"],
        {
            "국어": ["화법과 언어", "독서와 작문", "주제 탐구 독서"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "기하", "미적분Ⅱ"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문"],
            "과학": ["화학", "생명과학", "화학 반응의 세계", "세포와 물질대사", "생물의 유전", "기후변화와 환경생태"],
            "기술·가정/정보": ["정보"],
            "교양": ["생태와 환경"],
        },
    ),
    (
        "수학 / 컴퓨터",
        ["수학과", "통계학과", "인공지능공학부", "컴퓨터과학전공", "데이터사이언스전공"],
        {
            "국어": ["화법과 언어", "독서와 작문"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "기하", "미적분Ⅱ", "인공지능 수학", "실용 통계", "수학과제 탐구"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문"],
            "과학": ["물리학"],
            "기술·가정/정보": ["정보", "인공지능 기초", "데이터 과학"],
            "교양": ["논리와 사고"],
        },
    ),
    (
        "화공·고분자·에너지 / 재료 / 전기·전자 / 기계",
        ["화공생명공학부", "지능형전자시스템전공", "신소재물리전공", "기계시스템학부"],
        {
            "국어": ["화법과 언어", "독서와 작문"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "기하", "미적분Ⅱ"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문"],
            "과학": ["물리학", "화학", "생명과학", "역학과 에너지", "전자기와 양자", "물질과 에너지", "화학 반응의 세계"],
            "기술·가정/정보": ["정보", "인공지능 기초", "로봇과 공학세계", "창의 공학 설계"],
        },
    ),
    (
        "N.C.E(공학)",
        ["첨단공학부"],
        {
            "국어": ["화법과 언어", "독서와 작문"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "기하", "미적분Ⅱ"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문"],
            "과학": ["물리학", "역학과 에너지", "전자기와 양자", "물질과 에너지"],
            "기술·가정/정보": ["정보", "인공지능 기초", "창의 공학 설계"],
            "교양": ["논리와 사고"],
        },
    ),
    (
        "생활과학",
        ["의류학과"],
        {
            "국어": ["화법과 언어", "독서와 작문", "문학"],
            "수학": ["대수", "확률과 통계"],
            "영어": ["영어Ⅰ", "영어Ⅱ"],
            "사회": ["사회와 문화"],
            "과학": ["화학"],
            "예술": ["미술"],
            "기술·가정/정보": ["기술·가정", "생활과학 탐구"],
        },
    ),
    (
        "약학·한약학",
        ["약학부"],
        {
            "국어": ["화법과 언어", "독서와 작문"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "미적분Ⅱ"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문", "심화 영어"],
            "사회": ["현대사회와 윤리"],
            "과학": ["화학", "생명과학", "물질과 에너지", "화학 반응의 세계", "세포와 물질대사", "생물의 유전"],
            "교양": ["보건"],
        },
    ),
    (
        "N.C.E(인문사회 / 자연과학 / 공학)",
        ["자유전공학부"],
        {
            "국어": ["화법과 언어", "독서와 작문", "문학", "주제 탐구 독서", "문학과 영상"],
            "수학": ["대수", "미적분Ⅰ", "확률과 통계", "기하", "미적분Ⅱ"],
            "영어": ["영어Ⅰ", "영어Ⅱ", "영어 독해와 작문", "영미 문학 읽기", "영어 발표와 토론", "심화 영어"],
            "사회": ["세계시민과 지리", "세계사", "사회와 문화", "현대사회와 윤리"],
            "과학": ["물리학", "화학", "생명과학", "지구과학"],
        },
    ),
]


def _slug(text: str) -> str:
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


def ewha() -> dict:
    units = []
    for label, members, (sci_std, sci_deep) in EWHA_GROUPS:
        text = (
            f"수학 진로선택: 미적분Ⅱ 또는 기하 / 과학 일반선택: {', '.join(sci_std)} 중 1과목 / "
            f"과학 진로선택: {', '.join(sci_deep)} 중 2과목"
        )
        rec = _parsed(
            choices=[
                {"pick": 1, "from": EWHA_MATH},
                {"pick": 1, "from": sci_std},
                {"pick": 2, "from": sci_deep},
            ],
            text=text,
        )
        for college, name in members:
            units.append(
                {
                    "id": f"ewha-{_slug(college)}-{_slug(name)}",
                    "college": college,
                    "name": name,
                    "kind": "specified",
                    "core": _parsed(),
                    "recommended": rec,
                    "note": f"{label} · 권장 이수과목은 서류평가 전형에만 활용하며 정량 가감점은 없음(2028 안내문)",
                }
            )
    units.append(
        {
            "id": "ewha-no-spec",
            "college": "",
            "name": "권장 이수과목 미제시 모집단위",
            "kind": "no_spec",
            "core": _parsed(),
            "recommended": _parsed(),
            "note": "「권장 이수과목을 제시하지 않은 모집단위는 학생의 진로와 적성에 따라 과목을 자유롭게 "
            "선택해 이수하시기 바랍니다.」 — 2028학년도 대입전형 권장 이수과목 안내 1쪽",
        }
    )
    return {
        "id": "ewha",
        "name": "이화여자대학교",
        "short": "이화여대",
        "area": "서울",
        "kcueRegion": "수도권",
        "region": "01-capital",
        "sourceId": "ewha-2028",
        "status": "official-direct",
        "statusLabel": "대학 입학처 원문(2026.4)",
        "units": units,
        "dataNote": "자연계열 25개 모집단위만 과목을 제시했고, 인문계열·예체능 등은 대학이 "
        "'권장 이수과목을 제시하지 않는다'고 밝혔습니다.",
    }


def sookmyung() -> dict:
    units = []
    for label, names, by_area in SOOKMYUNG_MAPS:
        areas = list(by_area.keys())
        subjects = [s for subs in by_area.values() for s in subs]
        text_parts = [f"{area}: {', '.join(subs)}" for area, subs in by_area.items()]
        rec = _parsed(subjects=subjects, text=" / ".join(text_parts))
        for name in names:
            units.append(
                {
                    "id": f"sookmyung-{_slug(name)}",
                    "college": "",
                    "name": name,
                    "kind": "specified",
                    "core": _parsed(),
                    "recommended": rec,
                    "note": f"선택교과맵 범주 {label} · 지도에서 볼드체·밑줄로 표시한 이수 권장 과목"
                    f"(교과군 {', '.join(areas)}) · 이수하지 않아도 대입 평가에 불이익 없음",
                }
            )
    return {
        "id": "sookmyung",
        "name": "숙명여자대학교",
        "short": "숙명여대",
        "area": "서울",
        "kcueRegion": "수도권",
        "region": "01-capital",
        "sourceId": "sookmyung-2028",
        "status": "official-direct",
        "statusLabel": "대학 입학처 원문(2025.7)",
        "units": units,
        "dataNote": "모집단위별이 아니라 계열 범주(41개 학과, 10개 지도) 단위로 제시합니다. 같은 범주의 "
        "학과는 권장 과목이 같습니다.",
    }


def kaist() -> dict:
    note = (
        "KAIST는 2025.9.4. 공지에서 특정 과목을 핵심·권장·추천 이수과목으로 지정하지 않고 정량 평가도 "
        "하지 않는다고 밝혔습니다. 자신이 선택한 과목과 학습 결과를 종합·정성 평가합니다."
    )
    return {
        "id": "kaist",
        "name": "한국과학기술원(KAIST)",
        "short": "KAIST",
        "area": "대전",
        "kcueRegion": "",
        "region": "06-jeju-tech",
        "sourceId": "kaist-2025-policy",
        "status": "no_spec",
        "statusLabel": "별도 지정 없음(대학 공지)",
        "units": [
            {
                "id": "kaist-undergrad",
                "college": "",
                "name": "무학과(이공계열)",
                "kind": "no_spec",
                "core": _parsed(),
                "recommended": _parsed(),
                "note": "학과 구분 없이 모집해 1학년 말에 학과를 고릅니다(반도체시스템공학과 제외). " + note,
            },
            {
                "id": "kaist-semiconductor",
                "college": "",
                "name": "반도체시스템공학과",
                "kind": "no_spec",
                "core": _parsed(),
                "recommended": _parsed(),
                "note": "삼성전자 계약학과로 학과를 지정해 모집합니다. " + note,
            },
        ],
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


BOOKLET_NO_SPEC = "대교협 「2028 모집단위별 반영과목 및 대학별 권장과목 자료집」이 밝힌 '권장 이수과목 미지정 대학'이다. 진로와 적성에 따라 자유롭게 이수하면 된다."


def build() -> list[dict]:
    out = [yonsei(), ewha(), sookmyung(), kaist()]
    out.append(no_spec("sogang", "서강대학교", "서강대", "서울", "01-capital", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("skku", "성균관대학교", "성균관대", "서울", "01-capital", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("samyook", "삼육대학교", "삼육대", "서울", "01-capital", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("hansung", "한성대학교", "한성대", "서울", "01-capital", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("konyang", "건양대학교", "건양대", "충남", "02-chungcheong", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("sangji", "상지대학교", "상지대", "강원", "03-gangwon", "kcue-booklet", BOOKLET_NO_SPEC))
    out.append(no_spec("uiduk", "위덕대학교", "위덕대", "경북", "05-yeongnam", "kcue-booklet", BOOKLET_NO_SPEC))

    pending = [
        (
            "jeju",
            "제주대학교",
            "제주대",
            "제주",
            "06-jeju-tech",
            "입학처가 「2028학년도 대학입학전형 시행계획」(2026.4.30)을 공고했지만 그 안에 모집단위별 권장과목 표가 "
            "없고, 별도 권장과목 자료도 확인되지 않습니다(2026.12.9 확인). 시행계획 원문: "
            "https://ibsi.jejunu.ac.kr/10000048?bbs_seq=45629&mode=view",
        ),
        (
            "gist",
            "광주과학기술원(GIST)",
            "GIST",
            "광주",
            "06-jeju-tech",
            "2028 시행계획(2026.4)의 정원 내 모집단위는 무학과 '도전탐색과정' 하나이고 권장과목 표가 없습니다"
            "(2026.12.9 확인). 2학년 진학 때 전공을 선언합니다.",
        ),
        (
            "dgist",
            "대구경북과학기술원(DGIST)",
            "DGIST",
            "대구",
            "06-jeju-tech",
            "2028 시행계획(2026.4)의 모집단위는 기초학부·AI대학·반도체공학과이고 권장과목 표가 없습니다"
            "(2026.12.9 확인). 기초학부는 학과 없이 트랙으로 이수합니다.",
        ),
        (
            "unist",
            "울산과학기술원(UNIST)",
            "UNIST",
            "울산",
            "06-jeju-tech",
            "2028 시행계획(2026.4.30)에 모집단위 개설학과만 있고 권장과목 표가 없습니다(2026.12.9 확인). "
            "이공계열은 학과 없이 입학해 재학 중 학과를 고릅니다.",
        ),
        (
            "gwnu",
            "경상국립대학교",
            "경상국립대",
            "경남",
            "05-yeongnam",
            "입학처가 「2028학년도 대학입학전형 기본계획」(2026.4.30)을 공고했지만 권장 이수과목이 빠져 있고, "
            "별도 권장과목 게시물도 확인되지 않습니다(2026.12.9 확인). 원문: "
            "https://new.gnu.ac.kr/new/na/ntt/selectNttInfo.do?mi=4984&nttSn=6719803",
        ),
        (
            "pknu",
            "부경대학교",
            "부경대",
            "부산",
            "05-yeongnam",
            "입학처가 「2028학년도 대학입학전형 시행계획」(2026.4.30)을 공고했지만 권장과목 표가 없고, "
            "별도 자료도 확인되지 않습니다(2026.12.9 확인). 원문: "
            "https://iphak.pknu.ac.kr/pknu/board/board.htm?bbsid=notice&bltn_seq=1161",
        ),
        (
            "inu",
            "인천대학교",
            "인천대",
            "인천",
            "01-capital",
            "「2028학년도 대학입학전형 시행계획」(2026.4.30)에 권장과목 내용이 없고, 별도 자료도 확인되지 "
            "않습니다(2026.12.9 확인). 원문: https://admission.inu.ac.kr/",
        ),
        (
            "sejong",
            "세종대학교",
            "세종대",
            "서울",
            "01-capital",
            "입학처가 「2028학년도 대학입학전형 시행계획(안)」(2026.4.30)만 공고했고 모집단위별 권장과목 자료는 "
            "확인되지 않습니다(2026.12.9 확인). 원문: "
            "https://ipsi.sejong.ac.kr/ipsi/assistant/notice.do?articleNo=2641&mode=view",
        ),
        (
            "hongik",
            "홍익대학교",
            "홍익대",
            "서울",
            "01-capital",
            "「2028학년도 입학전형 시행계획」(2026.7.9 수정)에 권장과목 표가 없고, 입학처에 전공별 권장과목 "
            "안내가 게시되지 않았습니다(2026.12.9 확인). 원문: "
            "https://www.hongik.ac.kr/kr/admission/notice-admission.do?articleNo=151353&mode=view",
        ),
        (
            "hufs",
            "한국외국어대학교",
            "한국외대",
            "서울",
            "01-capital",
            "「2028학년도 대학입학전형시행계획(안)」에 모집단위별 권장(이수)과목이 명시되어 있지 않고, 별도 "
            "자료도 확인되지 않습니다(2026.12.9 확인). 원문: https://adms.hufs.ac.kr/index.do",
        ),
        (
            "snu-etc",
            "서울여자대학교",
            "서울여대",
            "서울",
            "01-capital",
            "「2028학년도 대학입학전형 시행계획」(2026.4.30)에 권장과목 표가 없고, 별도 자료도 확인되지 "
            "않습니다(2026.12.9 확인). 원문: https://admission.swu.ac.kr/bbs/board.php?bo_table=notice&wr_id=29265",
        ),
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
