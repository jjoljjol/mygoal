#!/usr/bin/env python3
"""엑셀(.xlsx) 읽기 — 표준 라이브러리만 사용한다.

이 저장소에는 pandas/openpyxl 을 설치하지 않고도 데이터를 다시 만들 수 있어야 한다.
xlsx 는 zip + XML 이므로 sharedStrings 와 sheet1 만 직접 읽는다.
"""
from __future__ import annotations

import re
import zipfile
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
T = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"


def _shared_strings(z: zipfile.ZipFile) -> list[str]:
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    out = []
    for si in root.findall("m:si", NS):
        out.append("".join(t.text or "" for t in si.iter(T)))
    return out


def _col(ref: str) -> int:
    letters = re.match(r"([A-Z]+)", ref).group(1)
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def read_sheet(path, sheet: str = "xl/worksheets/sheet1.xml") -> dict[int, dict[int, str]]:
    """{행번호: {열번호: 값}} — 빈 셀은 넣지 않는다."""
    with zipfile.ZipFile(path) as z:
        ss = _shared_strings(z)
        root = ET.fromstring(z.read(sheet))
    rows: dict[int, dict[int, str]] = {}
    for row in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
        r = int(row.get("r"))
        cells: dict[int, str] = {}
        for c in row.findall("m:c", NS):
            ref = c.get("r")
            kind = c.get("t")
            v = c.find("m:v", NS)
            if kind == "s" and v is not None:
                val = ss[int(v.text)]
            elif v is not None:
                val = v.text or ""
            else:
                val = "".join(t.text or "" for t in c.iter(T))
            val = (val or "").replace("\n", " ").strip()
            if val:
                cells[_col(ref)] = val
        rows[r] = cells
    return rows
