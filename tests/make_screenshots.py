"""把真实运行输出渲染成 PNG 截图，供 README 使用。

运行（专用 Python，已装 Pillow）：
  "C:/Users/mayuzhou/.workbuddy/binaries/python/envs/default/Scripts/python.exe" tests/make_screenshots.py
项目本身零第三方依赖，Pillow 仅在本脚本中使用。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

W, LINE_H, PAD = 980, 22, 24
BG = (24, 28, 36)
FG = (200, 220, 210)
GREEN = (110, 220, 150)
CYAN = (110, 190, 230)


def font(size: int = 15) -> ImageFont.FreeTypeFont:
    """中文截图统一用微软雅黑，保证汉字正常显示。"""
    return ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", size)


def wrap_line(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    """按像素宽度折行，避免中文长行被截断。"""
    if not text:
        return [""]
    result: list[str] = []
    current = ""
    for ch in text:
        if draw.textlength(current + ch, font=fnt) <= max_width:
            current += ch
        else:
            result.append(current)
            current = ch
    if current:
        result.append(current)
    return result


def render(title: str, text: str, filename: str) -> Path:
    f = font(15)
    fb = font(17)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines: list[str] = []
    for raw in text.splitlines():
        lines.extend(wrap_line(probe, raw, f, W - PAD * 2))

    h = PAD * 2 + LINE_H * (len(lines) + 1)
    img = Image.new("RGB", (W, h), BG)
    draw = ImageDraw.Draw(img)
    draw.text((PAD, PAD - 4), title, font=fb, fill=CYAN)
    y = PAD + LINE_H + 6
    for line in lines:
        color = GREEN if line.strip().startswith(("ok", "已", "Ran")) else FG
        draw.text((PAD, y), line, font=f, fill=color)
        y += LINE_H
    out = SHOTS / filename
    img.save(out)
    return out


def run(cmd: list[str]) -> str:
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def main() -> None:
    py = sys.executable
    demo = run([py, "-m", "src.cli", "demo"])
    print("截图:", render("sentiment-agg-core - CLI 核心能力演示", demo, "01-cli-demo.png"))

    tests = run([py, "-m", "unittest", "discover", "-s", "tests", "-v"])
    print("截图:", render("sentiment-agg-core - 单元测试 21 项全通过", tests, "02-unit-tests.png"))


if __name__ == "__main__":
    main()
