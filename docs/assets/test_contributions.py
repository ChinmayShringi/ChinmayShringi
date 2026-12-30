from datetime import date
import unittest
from xml.etree import ElementTree

import build_contributions as contributions


def pull_request(name, state="MERGED", title="Fix a bug", private=False, stars=0):
    return {"title": title, "state": state, "repository": {"nameWithOwner": name, "isPrivate": private, "stargazerCount": stars}}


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
        self.assertIn('alt="Google, 2 repositories"', html)
        for absent in ("In review", "Coro", "Netflix"):
            self.assertNotIn(absent, html)

    def test_only_the_first_company_starts_open_and_every_part_closes(self):
        html = contributions.render([
            pull_request("google/go-cloud"), pull_request("google/bumble"), pull_request("anthropics/buffa"),
            pull_request("OWASP/ASVS"), pull_request("example/tool"),
        ], date(2026, 12, 5))
        self.assertEqual((html.count("<details open>"), html.count("<details>")), (2, 4))
        self.assertEqual(html.count("</details>"), 6)
        self.assertLess(html.index("<details open><summary><picture>"), html.index("Google, 2 repositories"))

    def test_long_list_shows_the_best_known_repositories_and_opens_the_rest(self):
        stars = {f"google/repo-{number}": number for number in range(12)}
        html = contributions.expandable_chips({repo: ["Fix"] for repo in stars}, stars)
        shown, hidden = html.split("<details><summary><b>+5 more</b></summary>")
        self.assertEqual((shown.count("<code>"), hidden.count("<code>")), (7, 5))
        self.assertIn("<code>repo-11</code>", shown)
        self.assertIn("<code>repo-0</code>", hidden)
        few = {repo: ["Fix"] for repo in list(stars)[:9]}
        self.assertNotIn("<details>", contributions.expandable_chips(few, stars))

    def test_only_long_names_get_break_points(self):
        self.assertEqual(contributions.wrappable("SymbolicIndexingInterface.jl"), "Symbolic&#8203;Indexing&#8203;Interface.&#8203;jl")
        self.assertEqual(contributions.wrappable("BigQuery-Agent-Analytics-SDK"), "BigQuery-Agent-Analytics-SDK")

    def test_hover_text_is_escaped_and_limited(self):
        _, link = contributions.chip("a/b", ['Say "hi" <b>', "Two" + chr(0x2014), "Three", "Four", "Five"])
        self.assertIn('title="a/b&#10;&#10;• Say &quot;hi&quot; &lt;b&gt;&#10;• Two-&#10;• Three&#10;and 2 more"', link)

    def test_largest_group_comes_first_and_empty_groups_are_left_out(self):
        found = contributions.in_groups(contributions.COMPANIES, {
            "amd/gaia": ["Fix"], "openai/orchard": ["Fix"], "openai/codex-security": ["Fix"], "example/tool": ["Fix"],
        })
        self.assertEqual([(group[0], len(own)) for group, own in found], [("OpenAI", 2), ("AMD", 1)])

    def test_each_owner_has_one_group_and_each_group_its_own_banner(self):
        groups = contributions.COMPANIES + contributions.COMMUNITIES
        owners = [owner for *_, group in groups for owner in group]
        self.assertEqual(len(owners), len(set(owners)))
        self.assertFalse(contributions.DESCRIBED_ELSEWHERE & set(owners))
        self.assertEqual(len({contributions.banner_name(name) for name, *_ in groups}), len(groups))
        for path in contributions.OUT.glob("banner-*.svg"):
            self.assertIsNone(ElementTree.parse(path).getroot().get("viewBox"), path.name)

    def test_replaces_only_the_marked_section(self):
        start, end = contributions.START, contributions.END
        self.assertEqual(contributions.replace_section(f"a\n{start}\nold\n{end}\nb", "new"), f"a\n{start}\nnew\n{end}\nb")
        for invalid in ("", start, end + start, start + end + start + end):
            with self.assertRaises(ValueError):
                contributions.replace_section(invalid, "new")


if __name__ == "__main__":
    unittest.main()
