#!/usr/bin/env python3
"""MyGoal E2E 테스트 (Playwright · Chromium headless)

데스크톱 1280×900 / 모바일 390×844 두 뷰포트에서 실제 화면을 조작한다.
  · 지망 3곳 담기, 4번째 차단, 공통 과목·비교표 확인
  · 새로고침 후에도 지망이 남는지(localStorage)
  · 과목 로드맵: 이수 구분·교과군 필터, 내 지망만 보기, 이수 체크 저장
  · 마일스톤: 체크·진행률·내 항목 추가/삭제·초기화
  · 제도 가이드 페이지 핵심 수치
  · console error / pageerror 0건
  · 최종 스크린샷: downloads/mygoal-desktop.png, downloads/mygoal-mobile.png

사용법: python3 tests/e2e_test.py [-v]
"""
from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_DIR = ROOT.parents[1] / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

DESKTOP = {"width": 1280, "height": 900}
MOBILE = {"width": 390, "height": 844}


class Server:
    def __init__(self, root: Path) -> None:
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args, **kwargs):
                pass

        handler = functools.partial(Quiet, directory=str(root))
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()

    def url(self, path: str = "index.html") -> str:
        return f"http://127.0.0.1:{self.port}/{path}"


class Base(unittest.TestCase):
    server: Server
    browser = None
    pw = None

    @classmethod
    def setUpClass(cls):
        cls.server = Server(ROOT)
        cls.server.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.__exit__()

    def open(self, viewport, *, mobile=False):
        ctx = self.browser.new_context(
            viewport=viewport,
            device_scale_factor=2 if mobile else 1,
            is_mobile=mobile,
            has_touch=mobile,
            locale="ko-KR",
        )
        page = ctx.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        page.on(
            "console",
            lambda m: self.errors.append(f"console {m.type}: {m.text}") if m.type == "error" else None,
        )
        page.goto(self.server.url(), wait_until="networkidle")
        page.wait_for_selector(".uni", timeout=15000)
        return ctx, page

    # ---------- 도우미 ----------
    def pick(self, page, university: str, unit: str) -> None:
        page.fill("#searchInput", university)
        page.wait_for_timeout(250)
        row = page.locator(".uni").first
        self.assertIn(university, row.inner_text(), f"{university} 검색 결과가 다릅니다")
        head = row.locator(".uni-head")
        if head.get_attribute("aria-expanded") != "true":
            head.click()
        page.wait_for_timeout(150)
        target = page.locator(".unit", has_text=unit).first
        self.assertTrue(target.count() > 0, f"{university} {unit} 항목이 없습니다")
        target.click()
        page.wait_for_timeout(200)


class DesktopE2E(Base):
    def test_1_initial_render(self):
        ctx, page = self.open(DESKTOP)
        self.assertIn("MyGoal", page.title())
        self.assertIn("v2028.1", page.inner_text("#dataChip"))
        self.assertEqual(page.locator(".uni").count(), 69, "대학 69곳이 모두 보여야 한다")
        self.assertIn("2030", page.inner_text("#basisBand"), "상단 기준 안내 문구")
        self.assertEqual(self.errors, [])
        ctx.close()

    def test_2_region_filter_and_search(self):
        ctx, page = self.open(DESKTOP)
        page.locator("#regionChips .chip", has_text="수도권").click()
        page.wait_for_timeout(200)
        self.assertEqual(page.locator(".uni").count(), 35, "수도권 35곳")
        page.locator("#regionChips .chip", has_text="전체").click()
        page.wait_for_timeout(200)
        page.fill("#searchInput", "미적분Ⅱ")
        page.wait_for_timeout(350)
        hits = page.locator(".uni").count()
        self.assertTrue(0 < hits < 69, f"과목명 검색은 해당 대학만 남긴다 (결과 {hits})")
        self.assertIn("일치", page.inner_text("#pickerList"), "일치 모집단위 수 표시")
        page.locator(".uni-head").first.click()
        page.wait_for_timeout(250)
        self.assertIn("미적분Ⅱ", page.inner_text(".uni-body"), "펼치면 해당 모집단위가 보인다")
        page.locator("#searchClear").click()
        page.wait_for_timeout(250)
        self.assertEqual(page.locator(".uni").count(), 69)
        self.assertEqual(self.errors, [])
        ctx.close()

    def test_3_three_goals_common_and_matrix(self):
        ctx, page = self.open(DESKTOP)
        self.pick(page, "서울대", "컴퓨터공학부")
        self.pick(page, "고려대", "컴퓨터학과")
        self.pick(page, "연세대", "컴퓨터과학과")
        self.assertEqual(page.inner_text("#goalCount"), "3/3")
        self.assertEqual(page.locator(".goal-card").count(), 3)

        common = page.inner_text("#commonBody")
        self.assertIn("기하", common)
        self.assertIn("미적분Ⅱ", common)
        self.assertIn("2개", common)

        table = page.locator("#matrixTable")
        self.assertFalse(table.locator("xpath=..").locator("xpath=..").is_hidden(), "비교표가 보여야 한다")
        rows = table.locator("tbody tr")
        self.assertGreaterEqual(rows.count(), 2, "비교표 행")
        self.assertEqual(table.locator("thead th").count(), 4, "과목 + 지망 3열")

        # 4번째는 막는다
        page.fill("#searchInput", "부산대")
        page.wait_for_timeout(300)
        page.locator(".uni-head").first.click()
        page.wait_for_timeout(150)
        page.locator(".unit").first.click()
        page.wait_for_timeout(200)
        self.assertEqual(page.inner_text("#goalCount"), "3/3", "3곳을 넘지 않는다")
        self.assertIn("3곳", page.inner_text("#pickerHint"))

        # 새로고침해도 남는다
        page.reload(wait_until="networkidle")
        page.wait_for_selector(".goal-card")
        self.assertEqual(page.inner_text("#goalCount"), "3/3", "지망 저장")
        self.assertIn("기하", page.inner_text("#commonBody"))
        self.assertEqual(self.errors, [])

        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(DOWNLOAD_DIR / "mygoal-desktop.png"), full_page=False)
        ctx.close()

    def test_4_roadmap(self):
        ctx, page = self.open(DESKTOP)
        self.pick(page, "연세대", "컴퓨터과학과")
        page.click("#tab-roadmap")
        page.wait_for_timeout(300)
        self.assertEqual(page.locator(".subject").count(), 18, "공통 18과목")
        page.locator("#typeChips .chip", has_text="진로선택").click()
        page.wait_for_timeout(250)
        self.assertEqual(page.locator(".subject").count(), 64, "진로선택 64과목")
        page.locator("#areaChips .chip", has_text="수학").click()
        page.wait_for_timeout(250)
        names = page.locator(".subject h3").all_inner_texts()
        self.assertIn("미적분Ⅱ", names)
        self.assertIn("기하", names)
        self.assertNotIn("물리학", names)

        page.locator("#areaChips .chip", has_text="모든 교과").click()
        page.check("#onlyGoal")
        page.wait_for_timeout(250)
        only = page.locator(".subject h3").all_inner_texts()
        self.assertEqual(sorted(only), sorted(["미적분Ⅱ", "기하"]), "내 지망 과목만")

        # 이수 체크 → 새로고침 후 유지
        card = page.locator(".subject", has_text="미적분Ⅱ").first
        card.locator(".check", has_text="이수").click()
        page.wait_for_timeout(200)
        self.assertIn("이수 1과목", page.inner_text("#roadmapSummary"))
        page.reload(wait_until="networkidle")
        page.click("#tab-roadmap")
        page.wait_for_timeout(300)
        self.assertIn("이수 1과목", page.inner_text("#roadmapSummary"))
        page.uncheck("#onlyGoal")
        page.wait_for_timeout(200)

        # 미개설 → 공동교육과정 체크가 나타난다
        page.locator("#typeChips .chip", has_text="공통").click()
        page.wait_for_timeout(200)
        first = page.locator(".subject").first
        first.locator(".check", has_text="미개설").click()
        page.wait_for_timeout(200)
        self.assertTrue(first.locator(".check", has_text="공동교육과정").count() == 1)
        self.assertEqual(self.errors, [])
        ctx.close()

    def test_5_milestones(self):
        ctx, page = self.open(DESKTOP)
        page.click("#tab-milestones")
        page.wait_for_timeout(300)
        self.assertEqual(page.locator(".milestone").count(), 38)
        self.assertEqual(page.inner_text("#progressPct"), "0%")

        page.locator(".milestone input[type=checkbox]").first.check()
        page.wait_for_timeout(200)
        self.assertNotEqual(page.inner_text("#progressPct"), "0%")
        self.assertIn("1/38", page.inner_text("#progressDetail"))

        sem = page.locator(".sem").first
        sem.locator(".add-item input").fill("물리학 세특 보고서 마무리")
        sem.locator(".add-item button").click()
        page.wait_for_timeout(250)
        self.assertEqual(page.locator(".milestone").count(), 39)
        self.assertIn("물리학 세특 보고서 마무리", page.inner_text("#semesterList"))

        page.reload(wait_until="networkidle")
        page.click("#tab-milestones")
        page.wait_for_timeout(300)
        self.assertEqual(page.locator(".milestone").count(), 39, "내 항목 유지")

        custom = page.locator(".milestone", has_text="물리학 세특 보고서 마무리").first
        custom.locator("button", has_text="지우기").click()
        page.wait_for_timeout(250)
        self.assertEqual(page.locator(".milestone").count(), 38)

        page.locator("#resetMilestones").click()
        page.wait_for_timeout(200)
        self.assertEqual(page.inner_text("#progressPct"), "0%")
        self.assertEqual(self.errors, [])
        ctx.close()

    def test_6_data_panel_and_guide(self):
        ctx, page = self.open(DESKTOP)
        page.click("#tab-data")
        page.wait_for_timeout(300)
        box = page.inner_text("#coverageBox")
        self.assertIn("69곳", box)
        self.assertIn("자료 미확인", box)
        self.assertIn("한국대학교육협의회", page.inner_text("#sourceList"))
        self.assertEqual(self.errors, [])

        page.goto(self.server.url("guide.html"), wait_until="networkidle")
        text = page.inner_text("body")
        for needle in ["192", "1등급", "10%", "미적분Ⅱ", "통합사회", "정시", "특수외국어", "35종"]:
            self.assertIn(needle, text, f"가이드에 {needle} 가 있어야 한다")
        self.assertEqual(self.errors, [])
        ctx.close()


class MobileE2E(Base):
    def test_mobile_flow_and_screenshot(self):
        ctx, page = self.open(MOBILE, mobile=True)
        self.assertLessEqual(
            page.evaluate("document.documentElement.scrollWidth"),
            page.evaluate("document.documentElement.clientWidth"),
            "가로 스크롤이 생기면 안 된다",
        )
        self.pick(page, "서울대", "컴퓨터공학부")
        self.pick(page, "고려대", "컴퓨터학과")
        self.assertEqual(page.inner_text("#goalCount"), "2/3")
        self.assertIn("기하", page.inner_text("#commonBody"))

        page.click("#tab-milestones")
        page.wait_for_timeout(300)
        self.assertGreaterEqual(page.locator(".sem").count(), 6)
        page.click("#tab-goals")
        page.wait_for_timeout(300)
        # 지망 카드와 공통 과목이 한 화면에 보이도록 스크롤한 뒤 찍는다
        page.wait_for_timeout(1500)
        page.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
        page.evaluate(
            "() => { const r = document.getElementById('goalCards').getBoundingClientRect();"
            " window.scrollTo(0, window.scrollY + r.top - 260); }"
        )
        page.wait_for_timeout(700)
        page.evaluate(
            "() => { const r = document.getElementById('goalCards').getBoundingClientRect();"
            " window.scrollTo(0, window.scrollY + r.top - 260); }"
        )
        page.wait_for_timeout(400)
        page.screenshot(path=str(DOWNLOAD_DIR / "mygoal-mobile.png"), full_page=False)
        self.assertEqual(self.errors, [])
        ctx.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
