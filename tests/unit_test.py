#!/usr/bin/env python3
"""MyGoal 단위 테스트 실행기 (Playwright + Chromium headless).

tests/unit.html 을 띄우고 tests/unit.js 가 돌린 결과(window.__UNIT__)를 읽어 전부 통과했는지 본다.
데이터 파일을 실제로 읽으므로, 데이터가 바뀌면 여기서 먼저 깨진다.

사용법: python3 tests/unit_test.py [-v]
종료 코드 0 = 전부 통과
"""
from __future__ import annotations

import functools
import http.server
import json
import socketserver
import sys
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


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

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/tests/unit.html"


class UnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(ROOT)
        cls.server.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()
        cls.page = cls.browser.new_page()
        cls.errors: list[str] = []
        cls.page.on("pageerror", lambda e: cls.errors.append(str(e)))
        cls.page.goto(cls.server.url, wait_until="networkidle")
        cls.page.wait_for_function("window.__UNIT__ !== undefined", timeout=15000)
        cls.results = cls.page.evaluate("window.__UNIT__")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.__exit__()

    def test_no_page_errors(self):
        self.assertEqual(self.errors, [])

    def test_all_unit_cases_pass(self):
        failed = [r for r in self.results if not r["ok"]]
        detail = "\n".join(f"  FAIL {r['name']} — {r['msg']}" for r in failed)
        self.assertEqual(failed, [], f"{len(failed)}건 실패\n{detail}")

    def test_minimum_case_count(self):
        self.assertGreaterEqual(len(self.results), 12, json.dumps(self.results, ensure_ascii=False)[:400])


if __name__ == "__main__":
    unittest.main(verbosity=2)
