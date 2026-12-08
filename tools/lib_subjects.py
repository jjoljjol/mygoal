#!/usr/bin/env python3
"""대학 권장과목 표기의 파서.

대교협 엑셀의 `핵심과목`·`권장과목` 칸에는 세 가지가 섞여 있다.
  1) 과목명        예) 미적분Ⅱ, 세포와 물질대사
  2) 교과(군)명     예) 수학, 과학, 제2외국어/한문, 과학/사회
  3) 조건·서술      예) [물질과 에너지, 화학 반응의 세계 중 1과목], 수학(대수, 미적분Ⅰ),
                        계열 구분 없이 자신의 진로 및 적성을 고려하여 교과목 선택 이수

이 모듈은 1)·2)를 정형 토큰으로 뽑고 3)은 원문 그대로 남긴다. 확인되지 않은 이름을
과목으로 바꾸지 않는다 — 사전에 없는 표기는 `other` 로 남겨 검증 단계에서 눈에 띄게 한다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM = ROOT / "data" / "curriculum.json"

# 교과(군) 이름. 대학 자료는 "사회(역사/도덕 포함)"을 대개 "사회"로 줄여 쓴다.
AREA_KEYS = {
    "국어": "국어",
    "수학": "수학",
    "영어": "영어",
    "한국사": "한국사",
    "사회": "사회",
    "사회(역사/도덕포함)": "사회",
    "사회역사도덕포함": "사회",
    "역사": "사회",
    "일반사회": "사회",
    "윤리": "사회",
    "지리": "사회",
    "과학": "과학",
    "체육": "체육",
    "예술": "예술",
    "기술·가정/정보": "기술·가정/정보",
    "기술가정정보": "기술·가정/정보",
    "기술·가정": "기술·가정/정보",
    "기술가정": "기술·가정/정보",
    "정보": "기술·가정/정보",
    "제2외국어/한문": "제2외국어/한문",
    "제2외국어한문": "제2외국어/한문",
    "제2외국어": "제2외국어/한문",
    "한문": "제2외국어/한문",
    "교양": "교양",
}

# 여러 교과를 묶어 쓴 표기
AREA_PAIRS = {
    "과학사회": ["과학", "사회"],
    "사회과학": ["사회", "과학"],
    "국어수학영어": ["국어", "수학", "영어"],
}

# 대학 자료에만 쓰이는 옛 표기·줄임. 원문을 바꾸지 않고 대조용으로만 쓴다.
ALIASES = {
    "스포츠과학": "스포츠 과학",
    "영어독해와작문": "영어 독해와 작문",
    "확률과통계": "확률과 통계",
    "인공지능수학": "인공지능 수학",
    "경제수학": "경제 수학",
    "직무수학": "직무 수학",
    "수학과문화": "수학과 문화",
    "실용통계": "실용 통계",
    "수학과제탐구": "수학과제 탐구",
    "세포와물질대사": "세포와 물질대사",
    "생물의유전": "생물의 유전",
    "생물과유전": "생물의 유전",
    "물질과에너지": "물질과 에너지",
    "화학반응의세계": "화학 반응의 세계",
    "역학과에너지": "역학과 에너지",
    "전자기와양자": "전자기와 양자",
    "지구시스템과학": "지구시스템과학",
    "행성우주과학": "행성우주과학",
    "주제탐구독서": "주제 탐구 독서",
    "문학과영상": "문학과 영상",
    "직무의사소통": "직무 의사소통",
    "독서토론과글쓰기": "독서 토론과 글쓰기",
    "매체의사소통": "매체 의사소통",
    "언어생활탐구": "언어생활 탐구",
    "화법과언어": "화법과 언어",
    "독서와작문": "독서와 작문",
    "영어발표와토론": "영어 발표와 토론",
    "심화영어독해와작문": "심화 영어 독해와 작문",
    "심화영어": "심화 영어",
    "직무영어": "직무 영어",
    "영미문학읽기": "영미 문학 읽기",
    "실생활영어회화": "실생활 영어 회화",
    "미디어영어": "미디어 영어",
    "세계문화와영어": "세계 문화와 영어",
    "한국지리탐구": "한국지리 탐구",
    "도시의미래탐구": "도시의 미래 탐구",
    "동아시아역사기행": "동아시아 역사 기행",
    "역사로탐구하는현대세계": "역사로 탐구하는 현대 세계",
    "사회문제탐구": "사회문제 탐구",
    "금융과경제생활": "금융과 경제생활",
    "윤리문제탐구": "윤리문제 탐구",
    "기후변화와지속가능한세계": "기후변화와 지속가능한 세계",
    "기후변화와환경생태": "기후변화와 환경생태",
    "과학의역사와문화": "과학의 역사와 문화",
    "융합과학탐구": "융합과학 탐구",
    "세계시민과지리": "세계시민과 지리",
    "사회와문화": "사회와 문화",
    "사화와문화": "사회와 문화",  # 원문 오타
    "현대사회와윤리": "현대사회와 윤리",
    "윤리와사상": "윤리와 사상",
    "인문학과윤리": "인문학과 윤리",
    "국제관계의이해": "국제 관계의 이해",
    "법과사회": "법과 사회",
    "인공지능기초": "인공지능 기초",
    "데이터과학": "데이터 과학",
    "로봇과공학세계": "로봇과 공학세계",
    "생활과학탐구": "생활과학 탐구",
    "창의공학설계": "창의 공학 설계",
    "지식재산일반": "지식 재산 일반",
    "생애설계와자립": "생애 설계와 자립",
    "아동발달과부모": "아동발달과 부모",
    "소프트웨어와생활": "소프트웨어와 생활",
    "진로와직업": "진로와 직업",
    "생태와환경": "생태와 환경",
    "인간과철학": "인간과 철학",
    "논리와사고": "논리와 사고",
    "인간과심리": "인간과 심리",
    "교육의이해": "교육의 이해",
    "삶과종교": "삶과 종교",
    "한문고전읽기": "한문 고전 읽기",
    "언어생활과한자": "언어생활과 한자",
    "운동과건강": "운동과 건강",
    "스포츠문화": "스포츠 문화",
    "스포츠생활1": "스포츠 생활1",
    "스포츠생활2": "스포츠 생활2",
    "음악연주와창작": "음악 연주와 창작",
    "음악감상과비평": "음악 감상과 비평",
    "미술창작": "미술 창작",
    "미술감상과비평": "미술 감상과 비평",
    "음악과미디어": "음악과 미디어",
    "미술과매체": "미술과 매체",
    "프랑스회화": "프랑스어 회화",
    "독일회화": "독일어 회화",
    "중국회화": "중국어 회화",
    "일본회화": "일본어 회화",
    "물리": "물리학",
    "한국사1": "한국사",
    "한국사2": "한국사",
    "한국사(1)": "한국사",
    "한국사(2)": "한국사",
    "기본수학": "기본수학1",
}

SPACE = re.compile(r"[\s\u00a0]+")
ROMAN = re.compile(r"([가-힣])(III|II|I)(?!I)")


def norm(name: str) -> str:
    """대조용 키: 공백 제거 + 로마숫자 통일."""
    s = SPACE.sub("", name.strip())
    return ROMAN.sub(lambda m: m.group(1) + {"III": "Ⅲ", "II": "Ⅱ", "I": "Ⅰ"}[m.group(2)], s)


class Lexicon:
    def __init__(self, curriculum_path: Path = CURRICULUM) -> None:
        data = json.loads(curriculum_path.read_text(encoding="utf-8"))
        self.subjects: dict[str, dict] = {}
        for s in data["subjects"]:
            self.subjects[norm(s["name"])] = s
            self.subjects[s["key"]] = s
        self.areas = dict(AREA_KEYS)

    def subject(self, token: str) -> dict | None:
        k = norm(token)
        if k in self.subjects:
            return self.subjects[k]
        alias = ALIASES.get(k)
        if alias:
            return self.subjects.get(norm(alias))
        return None

    def area(self, token: str) -> list[str] | None:
        k = norm(token)
        if k in AREA_PAIRS:
            return AREA_PAIRS[k]
        if k in self.areas:
            return [self.areas[k]]
        return None


def _clean(token: str) -> str:
    t = token.strip()
    t = re.sub(r"^[-–—•·*※\s]+", "", t)
    t = re.sub(r"^[①②③④⑤]\s*", "", t)
    t = re.sub(r"\(단,[^)]*\)", "", t)
    return t.strip()


def _split_top(text: str) -> list[str]:
    """괄호·대괄호 밖의 쉼표에서만 자른다."""
    parts, depth, buf = [], 0, []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in ",，" and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf))
    return [p if p.strip() else p for p in parts]


EMPTY = {"", "-", "–", "—", "없음", "해당없음"}


def parse_cell(text: str, lex: Lexicon) -> dict | None:
    """한 칸을 {subjects, areas, choices, other, text} 로 바꾼다."""
    raw = (text or "").strip()
    if raw in EMPTY:
        return None

    subjects: list[str] = []
    areas: list[str] = []
    choices: list[dict] = []
    other: list[str] = []

    def add_subject(name: str) -> None:
        if name not in subjects:
            subjects.append(name)

    def add_area(a: str) -> None:
        if a not in areas:
            areas.append(a)

    # 1) [A, B 중 N과목] / [A 또는 B] 괄호군을 먼저 떼어 낸다.
    work = raw
    group_pattern = re.compile(r"\[([^\[\]]+?)\]")
    for m in list(group_pattern.finditer(raw)):
        inner = m.group(1).strip()
        pick = 1
        pm = re.search(r"중\s*(\d+)\s*과목", inner)
        if pm:
            pick = int(pm.group(1))
            inner = inner[: pm.start()].strip()
        inner = inner.replace("또는", ",")
        members = []
        for part in _split_top(inner):
            name = _clean(part)
            sub = lex.subject(name)
            if sub:
                members.append(sub["name"])
            elif name:
                other.append(name)
        if members:
            choices.append({"pick": pick, "from": members})
        work = work.replace(m.group(0), " ")

    # 2) 수학(대수, 미적분Ⅰ, 확률과 통계) 처럼 괄호 안에 과목을 나열한 표기
    paren_pattern = re.compile(r"([가-힣/\s·]+)\(([^()]+)\)")
    for m in list(paren_pattern.finditer(work)):
        label, inner = m.group(1).strip(), m.group(2)
        # "지구과학(행성우주과학 불요)" → 괄호 안을 과목으로 넣지 않는다
        if re.search(r"불요|제외|미포함", inner):
            hit_area = lex.area(label)
            if hit_area:
                for a in hit_area:
                    add_area(a)
            other.append(m.group(0).strip())
            work = work.replace(m.group(0), " ")
            continue
        # "사회(2과목)" 처럼 괄호 안이 과목 수 조건인 경우
        cm = re.match(r"^(\d+)\s*과목", inner.strip())
        if cm:
            hit_area = lex.area(label)
            if hit_area:
                for a in hit_area:
                    add_area(a)
            other.append(m.group(0).strip())
            work = work.replace(m.group(0), " ")
            continue
        inner_names = []
        for part in _split_top(inner):
            name = _clean(part)
            sub = lex.subject(name)
            if sub:
                inner_names.append(sub["name"])
        if inner_names:
            for nm in inner_names:
                add_subject(nm)
            hit_area = lex.area(label)
            if hit_area:
                for a in hit_area:
                    add_area(a)
            work = work.replace(m.group(0), " ")

    # 3) 남은 쉼표 구분 토큰
    for part in _split_top(work):
        token = _clean(part)
        if token.count(")") > token.count("("):
            token = token.rstrip(")").strip()
        if not token:
            continue
        # "-일반선택: 화법과 언어" 처럼 이수구분 라벨이 붙은 경우
        if ":" in token:
            token = _clean(token.split(":", 1)[1])
        if not token:
            continue
        # "기하 또는 미적분Ⅱ" · "물리학/화학/생명과학 중 1과목 이상" → 택1 조건
        if "또는" in token or re.search(r"중\s*\d+\s*과목", token):
            pick = 1
            pm = re.search(r"중\s*(\d+)\s*과목", token)
            if pm:
                pick = int(pm.group(1))
            head = token[: pm.start()].strip() if pm else token
            members, extra = [], []
            for chunk in re.split(r"또는|/", head):
                name = _clean(chunk)
                sub = lex.subject(name) if name else None
                if sub:
                    members.append(sub["name"])
                elif name:
                    extra.append(name)
            if members:
                choices.append({"pick": min(pick, len(members)), "from": members})
            if extra:
                other.append(" ".join(extra))
            continue
        sub = lex.subject(token)
        if sub:
            add_subject(sub["name"])
            continue
        hit_area = lex.area(token)
        if hit_area:
            for a in hit_area:
                add_area(a)
            continue
        # "제2외국어 관련 과목" 처럼 교과를 가리키는 서술
        area_words = [w for w in ("수학", "과학", "사회", "국어", "영어") if w in token]
        if area_words and len(token) <= 20 and ("과목" in token or "교과" in token or "관련" in token):
            for w in area_words:
                add_area(lex.area(w)[0])
            other.append(token)
            continue
        other.append(token)

    if not (subjects or areas or choices):
        return {"subjects": [], "areas": [], "choices": [], "other": other, "text": raw}
    return {"subjects": subjects, "areas": areas, "choices": choices, "other": other, "text": raw}


def parse_pair(core_text: str, rec_text: str, lex: Lexicon) -> dict:
    core = parse_cell(core_text, lex)
    rec = parse_cell(rec_text, lex)
    return {
        "core": core,
        "recommended": rec,
        "coreText": (core_text or "").strip(),
        "recText": (rec_text or "").strip(),
    }


def all_tokens(core_text: str, rec_text: str, lex: Lexicon) -> dict:
    """검증용: 한 칸에서 사전에 없는 표기만 모은다."""
    unknown = []
    for text in (core_text, rec_text):
        parsed = parse_cell(text, lex)
        if parsed:
            unknown.extend(parsed["other"])
    return {"unknown": unknown}


if __name__ == "__main__":
    lex = Lexicon()
    print("subjects in lexicon:", len(lex.subjects))
