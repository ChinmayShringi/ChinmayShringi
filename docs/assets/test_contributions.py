from datetime import date
import re
import unittest
from xml.etree import ElementTree

import build_contributions as contributions


def pull_request(name, state="MERGED", title="Fix a bug", private=False):
    return {"title": title, "state": state, "repository": {"nameWithOwner": name, "isPrivate": private}}


class ContributionsTest(unittest.TestCase):
    def test_keeps_only_public_repositories_of_other_owners_with_merged_work_first(self):
        kept = contributions.public_contributions([
            pull_request("google/go-cloud", "OPEN", "Second"), pull_request("google/go-cloud", title="First"),
            pull_request("google/keep-sorted", "CLOSED"), pull_request("example/secret", private=True),
            pull_request("ChinmayShringi/own"),
        ])
        self.assertEqual(contributions.titles_by_repository(kept), {"google/go-cloud": ["First", "Second"]})

    def test_shows_repository_names_without_status_columns(self):
        html = contributions.render([
            pull_request("google/go-cloud"), pull_request("dart-lang/test"), pull_request("anthropics/buffa", "OPEN"),
            pull_request("example/tool"), pull_request("rahilsinghi/Coro"),
        ], date(2026, 12, 5))
        self.assertIn("<b>4 merged</b></a> as of December 5, 2026", html)
        for label in ("go-cloud", "dart-lang/test", "buffa", "tool"):
            self.assertIn(f"<code>{label}</code>", html)
        self.assertIn('title="Google: 2 repositories"', html)
        for absent in ("In review", "Coro", "Netflix"):
            self.assertNotIn(absent, html)

    def test_only_long_names_get_break_points(self):
        self.assertEqual(contributions.wrappable("SymbolicIndexingInterface.jl"), "Symbolic&#8203;Indexing&#8203;Interface.&#8203;jl")
        self.assertEqual(contributions.wrappable("BigQuery-Agent-Analytics-SDK"), "BigQuery-Agent-Analytics-SDK")

    def test_hover_text_is_escaped_and_limited(self):
        _, link = contributions.chip("a/b", ['Say "hi" <b>', "Two" + chr(0x2014), "Three", "Four", "Five"])
        self.assertIn('title="a/b&#10;&#10;• Say &quot;hi&quot; &lt;b&gt;&#10;• Two-&#10;• Three&#10;and 2 more"', link)

    def test_every_row_of_the_wall_fills_the_table(self):
        names = [(f"Group {index}", index, (f"owner{index}",)) for index in range(6)]
        for count in range(1, 6):
            repositories = {f"owner{index}/repo": ["Fix"] for index in range(count)}
            repositories.update({f"owner5/repo{index}": ["Fix"] for index in range(contributions.FULL_WIDTH_FROM)})
            rows = contributions.wall(names, repositories).split("<tr>")[1:]
            self.assertTrue(all(sum(map(int, re.findall(r'colspan="(\d)"', row))) == contributions.GRID for row in rows))

    def test_each_owner_has_one_group_and_each_group_its_own_tile(self):
        groups = contributions.COMPANIES + contributions.COMMUNITIES
        owners = [owner for _, _, group in groups for owner in group]
        self.assertEqual(len(owners), len(set(owners)))
        self.assertFalse(contributions.DESCRIBED_ELSEWHERE & set(owners))
        self.assertEqual(len({contributions.tile_name(name) for name, _, _ in groups}), len(groups))
        for name, _, _ in groups:
            ElementTree.parse(contributions.OUT / contributions.tile_name(name))

    def test_replaces_only_the_marked_section(self):
        start, end = contributions.START, contributions.END
        self.assertEqual(contributions.replace_section(f"a\n{start}\nold\n{end}\nb", "new"), f"a\n{start}\nnew\n{end}\nb")
        for invalid in ("", start, end + start, start + end + start + end):
            with self.assertRaises(ValueError):
                contributions.replace_section(invalid, "new")


if __name__ == "__main__":
    unittest.main()
