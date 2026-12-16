"""Offline regression checks for English resources and selected Android theme pairs."""

import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

APP = Path(__file__).resolve().parents[1] / "android-app/app/src/main"


def luminance(hex_rgb):
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    channels = (linear(v / 255) for v in bytes.fromhex(hex_rgb))
    return math.fsum(c * w for c, w in zip(channels, (0.2126, 0.7152, 0.0722), strict=True))


def contrast(first, second):
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def main():
    strings = ElementTree.parse(APP / "res/values/strings.xml")
    labels = {s.attrib["name"]: s.text for s in strings.findall("string")}
    required = {
        "tagline": "Little Videos. Big Wonders.",
        "home": "Home",
        "watch": "Watch",
        "explore": "Explore",
        "learn": "Learn",
        "saved": "Saved",
        "profile": "Profile",
        "play": "Play",
        "pause": "Pause",
        "next": "Next",
        "previous": "Previous",
        "retry": "Try Again",
        "search": "Find something fun",
        "parent": "Ask a Parent",
        "google": "Continue with Google",
    }
    errors = [f"Expected English resource {key!r}" for key, label in required.items() if labels.get(key) != label]
    source = (APP / "java/com/pibzu/app/MainActivity.kt").read_text(encoding="utf-8")
    if "setLocale(Locale.ENGLISH)" not in source:
        errors.append("Review Android locale override")
    print(f"Checked {len(required)} English resources and locale selection")
    colors = dict(re.findall(r"val (\w+) = Color\(0xff([\da-fA-F]{6})\)", source))
    colors.update({"Black": "000000", "White": "ffffff"})
    pairs = [("Navy", bg) for bg in ("Cream", "White", "Mint", "Sky", "Lilac", "Rose", "Sun")]
    pairs.extend([("White", "Teal"), ("Teal", "Cream"), ("Black", "White")])
    for fg, bg in pairs:
        ratio = contrast(colors[fg], colors[bg])
        print(f"{fg} on {bg} {ratio:.2f} to 1")
        if ratio < 4.5:
            errors.append(f"Insufficient contrast for normal text using {fg} on {bg}")
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
