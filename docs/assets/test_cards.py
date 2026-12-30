import unittest
from xml.etree import ElementTree

import build_cards as cards


class CardsTest(unittest.TestCase):
    def test_files_are_current_valid_and_scale_without_a_view_box(self):
        for name, svg in cards.files().items():
            self.assertEqual((cards.OUT / name).read_text(encoding="utf-8"), svg, name)
            self.assertIsNone(ElementTree.fromstring(svg).get("viewBox"), name)

    def test_one_line_follows_another_and_stays_without_motion(self):
        svg = cards.slides("Quotes", "#fff", [("One & two", "A"), ("Three", "B")])
        self.assertIn("One &amp; two", svg)
        self.assertIn(f".s1 {{ animation-delay: {cards.SECONDS}s; }}", svg)
        self.assertIn(".slide { animation: none; } .s0 { opacity: 1; }", svg)


if __name__ == "__main__":
    unittest.main()
