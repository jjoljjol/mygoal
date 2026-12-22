# MyGoal — 고교학점제 · 2028/2030 대입 목표 로드맵

목표 대학·학과를 **3곳까지** 담아 각 모집단위의 **핵심·권장 과목**과 **공통으로 챙길 과목**을 한 화면에서 비교하고,
**2022 개정 교육과정 과목 로드맵**과 **고1~고3 학기별 마일스톤**으로 3년을 설계하는 무료 웹앱(PWA)입니다.

- 앱: <https://jjoljjol.github.io/mygoal/>
- 제도 가이드: <https://jjoljjol.github.io/mygoal/guide.html>
- 설치 없이 브라우저에서 열리고, 홈 화면에 추가하면 오프라인에서도 동작합니다.
- 서버도 계정도 없습니다. 지망·이수·마일스톤 표시는 브라우저(localStorage)에만 남습니다.

## 무엇이 들어 있나

| 구분 | 규모 |
| --- | ---: |
| 대학 | 69곳 (권역 6개) |
| 모집단위 | 1,482개 |
| 과목이 적힌 모집단위 | 880개 |
| 2022 개정 보통교과 과목 카탈로그 | 155과목 |
| 학기별 마일스톤 | 37개 (6학기) |

대학은 성격에 따라 넷으로 나눠 표시합니다.

| 상태 | 뜻 | 대학 수 |
| --- | --- | ---: |
| `official` | 대교협 「2028학년도 권역별 대학별 권장과목」 취합본 수록 | 46 |
| `official-direct` | 대학 입학처가 직접 낸 자료에서 옮김 | 4 (연세대·이화여대·숙명여대·서울시립대) |
| `no_spec` | 대학이 "별도 지정 없음(자율 이수)"을 공식 자료로 밝힘 | 8 (서강대·성균관대·건양대·삼육대·상지대·위덕대·한성대·KAIST) |
| `unverified` | 이 앱이 아직 자료를 확인하지 못함 — **과목을 비워 둠** | 11 |

**지어낸 데이터는 없습니다.** 확인하지 못한 대학은 과목 칸을 비우고 "자료 미확인"으로 따로 보여 주며,
과목이 없는 대학은 지망으로 담을 수 없습니다.

## 화면

### 1. 목표 비교
- 대학·학과 검색(학교명, 학과명, **과목명**), 권역 필터(수도권·충청·강원·호남·영남·제주·과기원)
- 지망 3곳까지 담기 → 각 지망의 핵심·권장 과목, 교과(군), 택일 조건, 대학 안내 문장
- **공통으로 챙길 과목**: 담은 지망 모두에서 이름이 나오는 과목과 그중 핵심 과목
- **목표별 비교표**: 과목 × 지망(핵심/권장/택일/—)

### 2. 과목 로드맵
- 공통(18) · 일반선택(35) · 진로선택(64) · 융합선택(38) 탭과 교과군 필터
- 과목마다 성적 산출 방식(5등급/미산출)과 수능 출제 여부 표시
- 내 지망 과목 강조 + "내 지망 과목만" 보기
- 이수 체크 / 학교 미개설 → **공동교육과정·온라인학교** 체크

### 3. 마일스톤
- 고1 1학기 ~ 고3 2학기 체크리스트(192학점, 5등급제, 통합수능, 수강신청, 세특, 공동교육과정)
- 내 항목 추가·삭제, 전체 달성률 진행 바, localStorage 저장

### 4. 데이터 현황
- 데이터 버전·기준일·커버리지, 상태별 대학 수, 권역별 표, 출처 링크, 업데이트 방법

## 데이터 기준

> 현재 공개 기준: **2028학년도 대학별 공식 권장과목(2029학년도 동일 체제)** ·
> 2027년 고1(2030 대입)은 2030 시행계획 공표 시 업데이트

- 2028 대입 = 2025년 고1 입학생(2022 개정 교육과정·고교학점제·내신 5등급제·통합형 수능 첫 적용).
- 권장과목은 대학이 밝힌 **참고자료**이며 필수 이수 조건이 아닙니다. 지원 전 각 대학 모집요강을 확인하세요.

## 구조

```
index.html              앱 (목표 비교·과목 로드맵·마일스톤·데이터 현황)
app.js                  화면 렌더링 + 교집합·비교표 계산 (window.MyGoal 로 노출)
styles.css              앱 스타일 (데스크톱 2열 / 모바일 1열)
guide.html              제도 가이드 (5등급제·통합수능·192학점·정시 학생부)
docs.css                문서 페이지 공통 스타일
privacy.html, terms.html
sw.js, manifest.webmanifest   오프라인·홈 화면 설치
icon.svg, icon-192.png, icon-512.png, icon-maskable-512.png
assets/og-image.png     1200×630 공유 이미지

data/
  regions/01-capital.json … 06-jeju-tech.json   ← 원본(권역별). 대학을 더할 때 여기에.
  sources.json           출처 레지스트리(기관·발행일·URL)
  sources/2028-kcue-regional-recommended-subjects.xlsx   대교협 취득 원본
  curriculum.json        2022 개정 보통교과 155과목 카탈로그
  policy.json            제도 요약(수치·출처)
  milestones.json        학기별 마일스톤 37개
  universities.json      배포용 묶음(build_data.py 가 생성)
  meta.json              버전·기준일·커버리지

tools/
  import_kcue.py         대교협 엑셀 → 권역 파일 (다시 돌려도 손으로 넣은 대학은 보존)
  import_direct.py       입학처 원문·미지정·미확인 대학
  merge_data.py          대학 하나 추가/수정 (검사 → 반영)
  build_data.py          권역 파일 → universities.json + meta.json
  validate_data.py       스키마·과목·출처·커버리지 검증
  build_curriculum.py    과목 카탈로그 생성
  make_icons.py          아이콘·og:image 생성
  lib_subjects.py        과목 표기 파서(교과군·택일 조건·서술 분리)
  xlsx_read.py           xlsx 읽기(표준 라이브러리만)

tests/
  data_tools_test.py     데이터·도구 검사 (python)
  unit_test.py           단위 테스트 (Playwright 로 tests/unit.html 실행)
  e2e_test.py            E2E (데스크톱 1280×900 / 모바일 390×844)
  pwa_test.py            매니페스트·아이콘·서비스 워커·오프라인
```

### 데이터 스키마 (요약)

```jsonc
// data/regions/01-capital.json
{
  "schemaVersion": "1.0",
  "region": "01-capital",
  "regionName": "수도권",
  "areas": ["서울", "경기", "인천"],
  "dataVersion": "2028.1",
  "lastUpdated": "2026-12-08",
  "universities": [
    {
      "id": "snu", "name": "서울대학교", "short": "서울대", "area": "서울",
      "sourceId": "kcue-2028", "status": "official", "statusLabel": "대교협 2028 취합본 수록",
      "units": [
        {
          "id": "snu-공과대학-컴퓨터공학부",
          "college": "공과대학", "name": "컴퓨터공학부", "kind": "specified",
          "core":        { "subjects": [], "areas": [], "choices": [], "other": [], "text": "" },
          "recommended": { "subjects": ["기하", "미적분Ⅱ"], "areas": ["과학"], "choices": [], "other": [],
                           "text": "기하, 미적분Ⅱ, 과학" },
          "note": "과학 교과의 진로선택 과목 중 3과목 이상"
        }
      ]
    }
  ]
}
```

`core`/`recommended` 의 `subjects` 는 **2022 개정 카탈로그에 있는 과목명만** 들어가고,
`validate_data.py` 가 **그 과목명이 `text`(원문 칸) 안에 실제로 있는지**까지 검사합니다.
원문 표기가 다른 경우(예: `물리`→`물리학`, `생물과 유전`→`생물의 유전`)만 `lib_subjects.ALIASES` 에 등록된
별칭으로 통과합니다. `areas` 는 교과(군), `choices` 는 `{pick, from}` 택일 조건, `text` 는 원문 그대로입니다.

### 업데이트하는 방법

```bash
# 1) 새 대교협 취합본이 나오면: data/sources/ 엑셀을 바꾸고
python3 tools/import_kcue.py          # 권역 파일 갱신(직접 넣은 대학은 보존)

# 2) 대학 하나를 더하거나 고칠 때
python3 tools/merge_data.py --file my-patch.json --check   # 검사만
python3 tools/merge_data.py --file my-patch.json --write   # 반영 + build + validate
#    형식 예시: docs/examples/patch-template.json

# 3) 묶고 검증
python3 tools/build_data.py
python3 tools/validate_data.py -v

# 4) 2030 시행계획이 나오면
#    권역 파일의 dataVersion / lastUpdated 를 올리고 3)을 다시 실행
```

## 테스트

```bash
pip install -r tests/requirements.txt
python3 -m playwright install chromium

python3 tests/data_tools_test.py     # 데이터·도구
python3 tests/unit_test.py           # 단위 테스트 (교집합·비교표·진행률)
python3 tests/e2e_test.py            # E2E (데스크톱·모바일, 스크린샷)
python3 tests/pwa_test.py            # PWA·오프라인
```

- E2E는 `downloads/mygoal-desktop.png`, `downloads/mygoal-mobile.png` 를 새로 찍습니다.
- 단위 테스트는 `tests/unit.html` 에서 실제 데이터를 읽어 `window.MyGoal` API를 검사합니다.
- 서버 목록은 테스트가 스스로 띄웁니다(127.0.0.1 임의 포트).

## 배포 (GitHub Pages)

이 저장소는 정적 파일만 있으므로 Pages 를 켜면 바로 열립니다.

1. <https://github.com/jjoljjol/mygoal/settings/pages> → **Build and deployment**
2. Source: **Deploy from a branch** → Branch: **main** / 폴더: **/(root)** → Save
3. 1~2분 뒤 <https://jjoljjol.github.io/mygoal/> 가 열립니다.

켜기 전에는 허브 카드의 "앱 열기" 링크가 404 입니다. Pages 를 켜면 그대로 동작합니다.

## 홈 화면 설치(PWA)

- `manifest.webmanifest` 에 192·512 PNG 아이콘과 maskable 아이콘이 있습니다.
- 앱은 `beforeinstallprompt` 를 가로채지 않습니다(`preventDefault()` 없음). 조건을 갖추면 안드로이드 크롬이
  설치 안내를 스스로 띄웁니다.
- `sw.js` 는 `docs.css`·`guide.html`·`privacy.html`·`terms.html`·데이터 JSON을 전부 미리 캐시하고,
  파일마다 `res.ok` 를 확인하며, fetch 실패는 `.catch` 로 캐시·안내 문구로 넘깁니다.

## 라이선스

코드는 MIT License(`LICENSE`). 수록한 권장과목 자료의 권리는 한국대학교육협의회와 각 대학에 있습니다.

---

## English

**MyGoal** is a free, offline-capable web app (PWA) that helps Korean high-school students plan the
2022-revised national curriculum around up to **three target university departments**.

- **Goal comparison** — pick up to three departments; see each department's *core* and *recommended*
  high-school subjects, subject-group requirements and conditional ("choose 1 of A/B") notes, plus the
  **subjects common to every target** and a subject × goal matrix.
- **Curriculum roadmap** — all 155 subjects of the 2022 revised general curriculum (common / general /
  career / convergence electives), with grade-scaling and CSAT-scope labels, my-target highlighting, and
  "not offered at my school → joint curriculum / online school" checkboxes.
- **Milestones** — 37 semester-by-semester tasks for grades 10–12 (192 credits, five-grade GPA system,
  the unified 2028 CSAT), with custom items and a progress bar saved in `localStorage`.
- **Data** — 69 universities across six regions, 1,482 departments, 880 with named subjects, compiled from
  the Korea Council for University Education's official 2028 regional recommended-subject workbooks and
  individual admissions offices. Nothing is invented: universities whose documents we could not verify are
  labelled *unverified* and left with empty subject fields.
- **No server, no account.** Everything stays in the browser.
- Code under the MIT License; the compiled subject data remains with KCUE and the respective universities.
