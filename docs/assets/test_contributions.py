from datetime import date
import unittest

import build_contributions as contributions


def pull_request(name, state, private=False):
    return {"state": state, "repository": {"nameWithOwner": name, "isPrivate": private}}


class ContributionsTest(unittest.TestCase):
    def test_counts_only_public_repositories_of_other_owners(self):
        counts = contributions.count_by_repository([
            pull_request("google/go-cloud", "MERGED"), pull_request("google/go-cloud", "MERGED"),
            pull_request("google/go-cloud", "OPEN"), pull_request("google/keep-sorted", "CLOSED"),
            pull_request("example/secret", "MERGED", private=True), pull_request("ChinmayShringi/own", "MERGED"),
        ])
        self.assertEqual(counts, {"google/go-cloud": {"MERGED": 2, "OPEN": 1}})

    def test_groups_companies_and_keeps_open_work_apart(self):
        html = contributions.render({
            "google/go-cloud": {"MERGED": 3, "OPEN": 0}, "golang/geo": {"MERGED": 0, "OPEN": 1},
            "anthropics/buffa": {"MERGED": 0, "OPEN": 1}, "example/tool": {"MERGED": 1, "OPEN": 0},
            "rahilsinghi/Coro": {"MERGED": 5, "OPEN": 0},
        }, date(2026, 12, 5))
        self.assertIn("9 of my pull requests were merged as of December 5, 2026, and 2 more are in review", html)
        google = next(line for line in html.splitlines() if "**Google**" in line)
        _, _, merged, review, _ = google.split("|")
        self.assertRegex(merged, r"\[go-cloud\]\(\S+\) \(3\)")
        self.assertIn("[golang/geo]", review)
        self.assertRegex(html, r"\*\*Anthropic\*\* \| - \| \[buffa\]")
        self.assertRegex(html, r"\*\*Merged\.\*\* \[example/tool\]\(\S+\)\n")
        self.assertNotIn("Coro", html)
        self.assertNotIn("Netflix", html)

    def test_each_owner_has_one_group(self):
        owners = [owner for _, _, group in contributions.COMPANIES + contributions.COMMUNITIES for owner in group]
        self.assertEqual(len(owners), len(set(owners)))
        self.assertFalse(contributions.DESCRIBED_ELSEWHERE & set(owners))

    def test_replaces_only_the_marked_section(self):
        start, end = contributions.START, contributions.END
        self.assertEqual(contributions.replace_section(f"a\n{start}\nold\n{end}\nb", "new"), f"a\n{start}\nnew\n{end}\nb")
        for invalid in ("", start, end + start, start + end + start + end):
            with self.assertRaises(ValueError):
                contributions.replace_section(invalid, "new")


if __name__ == "__main__":
    unittest.main()
