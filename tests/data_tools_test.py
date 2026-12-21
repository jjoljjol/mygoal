#!/usr/bin/env python3
"""데이터 도구 검사 — 데이터 자체와 업데이트 도구가 함께 맞는지 본다.

  · tools/validate_data.py 가 통과하는지
  · data/universities.json 이 지금의 권역 파일과 같은지(묶은 결과가 최신인지)
  · tools/merge_data.py --check 가 형식 예시를 통과시키는지
  · 잘못된 패치(없는 과목·없는 출처)를 실제로 막는지

사용법: python3 tests/data_tools_test.py [-v]
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
sys.path.insert(0, str(ROOT / "tools"))


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DataToolsTest(unittest.TestCase):
    def test_validate_data_passes(self):
        res = run("tools/validate_data.py")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("검증 통과", res.stdout)

    def test_built_bundle_is_current(self):
        before = digest(ROOT / "data" / "universities.json")
        res = run("tools/build_data.py")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        after = digest(ROOT / "data" / "universities.json")
        self.assertEqual(before, after, "universities.json 이 최신이 아닙니다. build_data.py 를 다시 돌리세요.")

    def test_every_source_row_is_in_the_data(self):
        """대교협 엑셀의 1,358행이 하나도 빠짐없이 앱 데이터에 들어갔는지."""
        from xlsx_read import read_sheet

        rows = read_sheet(ROOT / "data" / "sources" / "2028-kcue-regional-recommended-subjects.xlsx")
        merged = json.loads((ROOT / "data" / "universities.json").read_text(encoding="utf-8"))
        by_source = {}
        for region in merged["regions"]:
            for u in region["universities"]:
                if u.get("sourceName"):
                    by_source[u["sourceName"]] = u

        checked = 0
        missing = []
        superseded = {"서울시립대"}  # 2026.12.11 입학처 이수 권장과목 안내(official-direct)로 대체
        for r in sorted(rows):
            if r < 5:
                continue
            c = rows[r]
            if not c.get(3):
                continue
            if c[3] in superseded:
                continue
            university = by_source.get(c[3])
            self.assertIsNotNone(university, f"권역 데이터에 없는 대학: {c[3]}")
            college = c.get(4, "")
            name = c.get(5, "") or college
            if not c.get(5):
                college = ""
            core = (c.get(6, "") or "").strip()
            rec = (c.get(7, "") or "").strip()

            def same(a: str, b: str) -> bool:
                return a == b or (b in ("", "-") and a == "")

            hit = any(
                same(un["core"]["text"], core) and same(un["recommended"]["text"], rec)
                for un in university["units"]
                if un["name"] == name
            )
            checked += 1
            if not hit:
                missing.append(f"{c[3]} {college} {name}")
        self.assertGreaterEqual(checked, 1300)
        self.assertEqual(missing, [], f"엑셀에 있으나 앱 데이터에 없는 행: {missing[:5]}")

    def test_merge_data_accepts_template(self):
        res = run("tools/merge_data.py", "--file", "docs/examples/patch-template.json", "--check")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("검사 통과", res.stdout)

    def test_merge_data_rejects_unknown_subject(self):
        patch = json.loads((ROOT / "docs" / "examples" / "patch-template.json").read_text(encoding="utf-8"))
        patch["university"]["units"][0]["core"]["subjects"] = ["존재하지않는과목"]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(patch, fh, ensure_ascii=False)
            tmp = Path(fh.name)
        try:
            res = run("tools/merge_data.py", "--file", str(tmp), "--check")
            self.assertEqual(res.returncode, 1, res.stdout)
            self.assertIn("존재하지않는과목", res.stdout)
        finally:
            tmp.unlink()

    def test_merge_data_rejects_unknown_source(self):
        patch = json.loads((ROOT / "docs" / "examples" / "patch-template.json").read_text(encoding="utf-8"))
        patch.pop("source")
        patch["university"]["sourceId"] = "no-such-source"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(patch, fh, ensure_ascii=False)
            tmp = Path(fh.name)
        try:
            res = run("tools/merge_data.py", "--file", str(tmp), "--check")
            self.assertEqual(res.returncode, 1, res.stdout)
            self.assertIn("출처", res.stdout)
        finally:
            tmp.unlink()


if __name__ == "__main__":
    unittest.main(verbosity=2)
