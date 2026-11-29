import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
THEME = json.loads((ROOT / "assets/theme/bacen-theme.json").read_text(encoding="utf-8"))


def _lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_six_data_colors():
    assert len(THEME["dataColors"]) == 6


def test_text_contrast_aa():
    assert contrast(THEME["foreground"], THEME["background"]) >= 4.5
    for cls in THEME["textClasses"].values():
        assert contrast(cls["color"], "#12303D") >= 4.5


def test_data_colors_vs_surface_3_to_1():
    for c in THEME["dataColors"]:
        assert contrast(c, THEME["background"]) >= 3.0


def test_fonts_segoe():
    for cls in THEME["textClasses"].values():
        assert cls["fontFace"].startswith("Segoe UI")


def test_spec_matches_theme():
    import sys
    sys.path.insert(0, str(ROOT))
    from tools import report_spec as s
    assert s.CATEGORICAL == THEME["dataColors"]
    assert s.BG == THEME["background"]
