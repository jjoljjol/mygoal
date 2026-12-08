#!/usr/bin/env python3
"""앱 아이콘과 공유 이미지(og:image)를 만든다. Pillow 만 있으면 된다.

생성물
  icon-192.png           192×192  any
  icon-512.png           512×512  any
  icon-maskable-512.png  512×512  maskable (배경 꽉 채우고 그림 80%)
  assets/og-image.png    1200×630  og:image / twitter card

사용법: python3 tools/make_icons.py
한글 폰트는 다음 순서로 찾는다: $MYGOAL_FONT, /workspace/fonts/NotoSansKR.ttf,
/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf, /usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc
"""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SS = 4  # supersample

PAPER = (247, 244, 238)
INK = (31, 42, 55)
TEAL = (15, 123, 108)
TEAL_DARK = (11, 91, 80)
ORANGE = (180, 85, 45)
GOLD = (168, 120, 10)
LINE = (207, 197, 177)


def find_font() -> str | None:
    cands = [
        os.environ.get("MYGOAL_FONT", ""),
        "/workspace/fonts/NotoSansKR.ttf",
        "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for c in cands:
        if c and Path(c).exists():
            return c
    return None


def rounded(size: int, radius_ratio: float = 0.22, bg=None, maskable: bool = False) -> Image.Image:
    """아이콘 한 장. maskable 은 배경을 꽉 채우고 그림을 80% 로 줄인다."""
    box = size * SS
    img = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable:
        d.rectangle([0, 0, box, box], fill=PAPER)
        scale, offset = 0.8, (box * 0.1, box * 0.1)
    else:
        r = int(box * radius_ratio)
        d.rounded_rectangle([0, 0, box - 1, box - 1], radius=r, fill=PAPER)
        d.rounded_rectangle([0, 0, box - 1, box - 1], radius=r, outline=LINE, width=max(1, box // 90))
        scale, offset = 0.86, (box * 0.07, box * 0.07)

    # 그림 영역
    art = box * scale
    ox, oy = offset
    cx, cy = ox + art / 2, oy + art / 2

    # 과녁(목표) — 바깥 고리, 안쪽 고리, 중심
    def circle(r, **kw):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], **kw)

    circle(art * 0.40, outline=TEAL, width=int(art * 0.055))
    circle(art * 0.26, outline=TEAL_DARK, width=int(art * 0.045))
    circle(art * 0.115, fill=ORANGE)

    # 체크 표시(이수) — 오른쪽 아래
    pts = [
        (cx + art * 0.02, cy + art * 0.30),
        (cx + art * 0.14, cy + art * 0.41),
        (cx + art * 0.33, cy + art * 0.17),
    ]
    d.line(pts, fill=GOLD, width=int(art * 0.07), joint="curve")
    for p in pts:
        d.ellipse([p[0] - art * 0.035, p[1] - art * 0.035, p[0] + art * 0.035, p[1] + art * 0.035], fill=GOLD)

    small = img.resize((size, size), Image.LANCZOS)
    if maskable:
        return small
    # 둥근 모서리 밖을 투명하게
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * radius_ratio), fill=255)
    small.putalpha(mask)
    return small


def og_image(font_path: str | None) -> Image.Image:
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)

    for x in range(0, w, 48):
        d.line([(x, 0), (x, h)], fill=(240, 235, 224))
    d.rectangle([0, 0, w, 8], fill=TEAL)

    def font(size):
        if font_path:
            try:
                return ImageFont.truetype(font_path, size)
            except OSError:
                pass
        return ImageFont.load_default()

    def fit(text, size, max_width, minimum=18):
        """폭에 맞춰 글자 크기를 줄인다."""
        while size > minimum:
            f = font(size)
            if d.textlength(text, font=f) <= max_width:
                return f
            size -= 2
        return font(minimum)

    col_max = 660

    # 목표 마크(과녁) + 이름
    d.ellipse([72, 76, 120, 124], outline=TEAL, width=6)
    d.ellipse([86, 90, 106, 110], fill=ORANGE)
    d.text((136, 78), "MyGoal", font=font(44), fill=INK)

    d.text((72, 158), "고교학점제 · 2028/2030", font=fit("고교학점제 · 2028/2030", 52, col_max), fill=INK)
    d.text((72, 224), "대입 목표 로드맵", font=fit("대입 목표 로드맵", 60, col_max), fill=INK)

    for i, line in enumerate([
        "지망 3곳의 핵심·권장 과목, 공통 교과를 한눈에",
        "2022 개정 과목 로드맵 · 학기별 마일스톤",
    ]):
        y = 320 + i * 46
        d.text((74, y), line, font=fit(line, 28, col_max), fill=(70, 84, 100))

    # 오른쪽 미니 카드 (공통 과목 요약)
    card_x, card_y, card_w, card_h = 786, 118, 342, 392
    d.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=22, fill=(255, 253, 248),
                        outline=LINE, width=2)
    d.text((card_x + 24, card_y + 20), "공통으로 챙길 과목", font=font(23), fill=INK)
    rows = [("기하", TEAL), ("미적분Ⅱ", TEAL), ("확률과 통계", ORANGE), ("물리학", (47, 110, 168)),
            ("세포와 물질대사", (47, 110, 168))]
    for i, (label, color) in enumerate(rows):
        y = card_y + 76 + i * 46
        d.rounded_rectangle([card_x + 24, y, card_x + 46, y + 22], radius=11, fill=color)
        d.text((card_x + 58, y - 5), label, font=font(22), fill=(40, 52, 66))
    d.text((card_x + 24, card_y + 322), "대학 64곳 · 모집단위 1,407개", font=font(18), fill=(95, 107, 121))

    d.rectangle([0, h - 78, w, h], fill=(31, 42, 55))
    d.text((72, h - 56), "jjoljjol.github.io/mygoal  ·  무료 · 설치 없음 · 오프라인 동작",
           font=font(23), fill=(240, 236, 226))
    return img


def main() -> None:
    font_path = find_font()
    if not font_path:
        print("경고: 한글 폰트를 찾지 못했습니다. og:image 의 한글이 네모로 나올 수 있습니다.")

    icon192 = rounded(192)
    icon512 = rounded(512)
    mask = rounded(512, maskable=True)
    icon192.save(ROOT / "icon-192.png")
    icon512.save(ROOT / "icon-512.png")
    mask.save(ROOT / "icon-maskable-512.png")

    (ROOT / "assets").mkdir(exist_ok=True)
    og = og_image(font_path)
    og.save(ROOT / "assets" / "og-image.png", optimize=True)
    print("wrote icon-192.png, icon-512.png, icon-maskable-512.png, assets/og-image.png")
    for p in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "assets/og-image.png"):
        im = Image.open(ROOT / p)
        print(" ", p, im.size, im.mode)


if __name__ == "__main__":
    main()
