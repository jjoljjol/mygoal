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
