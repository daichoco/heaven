import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def contrast_ratio(first, second):
    def luminance(color):
        channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class SharedDocsAccessibilityTests(unittest.TestCase):
    def test_accent_text_and_focus_colors_meet_contrast_thresholds(self):
        css = (ROOT / "docs" / "common.css").read_text(encoding="utf-8")
        theme_blocks = re.findall(r":root\s*\{([^}]*)\}", css)
        self.assertEqual(len(theme_blocks), 2)

        for theme, block in zip(("light", "dark"), theme_blocks):
            with self.subTest(theme=theme):
                colors = dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", block))
                for background in ("--accent", "--accent-hover"):
                    self.assertGreaterEqual(
                        contrast_ratio(colors["--accent-fg"], colors[background]),
                        4.5,
                    )
                self.assertGreaterEqual(
                    contrast_ratio(colors["--accent"], colors["--bg"]),
                    3.0,
                )


if __name__ == "__main__":
    unittest.main()
