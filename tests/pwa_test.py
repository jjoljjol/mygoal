#!/usr/bin/env python3
"""MyGoal PWA 점검 (Playwright + 정적 검사)

  · manifest: 이름·start_url·scope·192/512 PNG 아이콘·maskable 아이콘
  · 아이콘 실제 크기(PNG 헤더)와 og:image 1200×630
  · 서비스 워커 등록, 셸·데이터 JSON precache(Cache Storage 에 실제로 들어갔는지)
  · 오프라인으로 바꿔 새로고침해도 앱이 뜨고 데이터가 남아 있는지
  · beforeinstallprompt 를 가로채지 않는지(preventDefault 없음)
  · 필수 문서 페이지(guide/privacy/terms) 응답

사용법: python3 tests/pwa_test.py [-v]
"""
from __future__ import annotations

import functools
import http.server
import json
import socketserver
import struct
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:26]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path.name} 은 PNG 가 아닙니다")
    w, h = struct.unpack(">II", data[16:24])
    return w, h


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


class PwaTest(unittest.TestCase):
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

    def test_manifest_and_icons(self):
        manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest["lang"], "ko")
        self.assertEqual(manifest["start_url"], "./")
        self.assertEqual(manifest["scope"], "./")
        self.assertEqual(manifest["display"], "standalone")
        sizes = {(i["sizes"], i.get("purpose", "any")) for i in manifest["icons"]}
        self.assertIn(("192x192", "any"), sizes)
        self.assertIn(("512x512", "any"), sizes)
        self.assertIn(("512x512", "maskable"), sizes)

        self.assertEqual(png_size(ROOT / "icon-192.png"), (192, 192))
        self.assertEqual(png_size(ROOT / "icon-512.png"), (512, 512))
        self.assertEqual(png_size(ROOT / "icon-maskable-512.png"), (512, 512))
        self.assertEqual(png_size(ROOT / "assets" / "og-image.png"), (1200, 630))

    def test_html_links_and_adsense(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('rel="manifest"', html)
        self.assertIn("assets/og-image.png", html)
        self.assertIn("ca-pub-9123074917105769", html)
        for page in ("guide.html", "privacy.html", "terms.html", "docs.css"):
            self.assertTrue((ROOT / page).exists(), page)

    def test_service_worker_does_not_block_install_prompt(self):
        app = (ROOT / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("beforeinstallprompt", app, "설치 안내를 가로채지 않는다")
        sw = (ROOT / "sw.js").read_text(encoding="utf-8")
        for needed in ("docs.css", "guide.html", "privacy.html", "terms.html",
                       "data/universities.json", "data/curriculum.json"):
            self.assertIn(needed, sw, f"{needed} precache 목록")
        self.assertIn("res.ok", sw, "응답 성공 여부 검사")
        self.assertIn(".catch(", sw, "fetch 실패 안전 처리")

    def test_offline_and_precache(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.goto(self.server.url(), wait_until="networkidle")
        page.wait_for_selector(".uni")
        # 서비스 워커가 등록되고 활성화될 때까지
        page.wait_for_function(
            "navigator.serviceWorker.ready.then(() => true)", timeout=15000
        )
        page.wait_for_timeout(1200)
        cached = page.evaluate(
            """async () => {
                const names = await caches.keys();
                const out = [];
                for (const n of names) {
                    const c = await caches.open(n);
                    const keys = await c.keys();
                    keys.forEach((r) => out.push(new URL(r.url).pathname));
                }
                return out;
            }"""
        )
        joined = " ".join(cached)
        for needle in ("styles.css", "docs.css", "guide.html", "data/universities.json",
                       "data/curriculum.json", "manifest.webmanifest"):
            self.assertIn(needle, joined, f"{needle} 가 캐시에 없다")

        # 오프라인 전환 후 새로고침
        ctx.set_offline(True)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector(".uni", timeout=15000)
        self.assertEqual(page.locator(".uni").count(), 64, "오프라인에서도 대학 목록")
        self.assertIn("v2028.1", page.inner_text("#dataChip"))
        ctx.set_offline(False)
        ctx.close()

    def test_doc_pages_render(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for path in ("guide.html", "privacy.html", "terms.html"):
            resp = page.goto(self.server.url(path), wait_until="networkidle")
            self.assertEqual(resp.status, 200, path)
            self.assertGreater(len(page.inner_text("body").strip()), 400, path)
        self.assertEqual(errors, [])
        ctx.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
