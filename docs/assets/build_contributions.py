"""Refresh the README list of repositories with my pull requests, using an authenticated GitHub CLI."""

from collections import defaultdict
from datetime import date
from html import escape
import json
from pathlib import Path
import subprocess


ACCOUNT = "ChinmayShringi"
README = Path(__file__).resolve().parents[2] / "README.md"
START = "<!-- contributed-repositories:start -->"
END = "<!-- contributed-repositories:end -->"

# Name, GitHub avatar id for the logo, GitHub owners. Repositories of the first owner are shown by short name.
COMPANIES = (
    ("Google", 1342004, ("google", "angular", "ChromeDevTools", "cloudspannerecosystem", "dart-lang", "firebase",
                         "golang", "google-ai-edge", "google-deepmind", "googleads", "googleapis", "GoogleChrome",
                         "GoogleChromeLabs", "GoogleCloudPlatform", "Kaggle")),
    ("NVIDIA", 1728152, ("NVIDIA", "ai-dynamo", "NVIDIA-NeMo", "NVlabs", "rapidsai")),
    ("Amazon Web Services", 2232217, ("aws", "aws-controllers-k8s", "aws-powertools", "aws-samples", "awslabs", "cdklabs")),
    ("OpenAI", 14957082, ("openai",)),
    ("Anthropic", 76263028, ("anthropics",)),
    ("Microsoft", 6154722, ("microsoft",)),
    ("GitHub", 9919, ("github",)),
    ("AMD", 430818, ("amd",)),
    ("IBM", 1459110, ("IBM", "carbon-design-system")),
    ("Red Hat", 33972111, ("RedHatOfficial", "quay", "redhat-developer")),
    ("Netflix", 913567, ("Netflix",)),
    ("Docker", 5429470, ("docker",)),
    ("LangChain", 126733545, ("langchain-ai",)),
    ("Rapid7", 1013671, ("rapid7",)),
)
# CNCF membership follows https://github.com/cncf/landscape/blob/master/landscape.yml
COMMUNITIES = (
    ("Cloud Native Computing Foundation", 13455738, (
        "cncf", "cedar-policy", "cozystack", "dapr", "falcosecurity", "fluent", "hwameistor", "inspektor-gadget",
        "k8sgpt-ai", "kaito-project", "kubeflow", "kubescape", "open-feature", "oras-project", "oscal-compass",
        "projectcontour", "theupdateframework")),
    ("NYU Secure Systems Lab", 9352491, ("secure-systems-lab", "Lind-Project")),
    ("Apache Software Foundation", 47359, ("apache",)),
    ("OWASP", 155815, ("OWASP",)),
    ("Bazel Contrib", 91752542, ("bazel-contrib",)),
    ("OneBusAway", 1428806, ("OneBusAway",)),
    ("D Language", 565913, ("dlang",)),
    ("SciML", 21238080, ("SciML",)),
    ("JuliaAI", 80715868, ("JuliaAI",)),
    ("dora-rs", 99922143, ("dora-rs",)),
)
# Team and hackathon projects, which the README describes in its own tables.
DESCRIBED_ELSEWHERE = {"bblackheart013", "BMG2001nyu", "rahilsinghi", "sariyarizwan", "spotlight-security-ai", "zwangsyc"}

QUERY = """query($endCursor: String) { user(login: "%s") { pullRequests(first: 100, after: $endCursor) {
  pageInfo { hasNextPage endCursor }
  nodes { state repository { nameWithOwner isPrivate } } } } }""" % ACCOUNT


def fetch_pull_requests():
    result = subprocess.run(["gh", "api", "graphql", "--paginate", "--slurp", "-f", "query=" + QUERY],
                            capture_output=True, text=True, check=True)
    return [node for page in json.loads(result.stdout) for node in page["data"]["user"]["pullRequests"]["nodes"]]


def count_by_repository(pull_requests):
    """Merged and open counts for public repositories of other owners. Closed pull requests are left out."""
    counts = defaultdict(lambda: {"MERGED": 0, "OPEN": 0})
    for pull_request in pull_requests:
        repository = pull_request["repository"]
        name = repository["nameWithOwner"]
        if repository["isPrivate"] or name.split("/")[0].lower() == ACCOUNT.lower() or pull_request["state"] == "CLOSED":
            continue
        counts[name][pull_request["state"]] += 1
    return dict(counts)


def links(repositories, state, main_owner=None):
    found = []
    for name, counts in repositories.items():
        if not counts[state]:
            continue
        owner, short = name.split("/")
        label = short if owner == main_owner else name
        times = f" ({counts[state]})" if counts[state] > 1 else ""
        found.append((label.lower(), f"[{label}](https://github.com/{name}/pulls?q=is%3Apr+author%3A{ACCOUNT}){times}"))
    return " · ".join(link for _, link in sorted(found))


def total(repositories, state):
    return sum(counts[state] for counts in repositories.values())


def table(heading, groups, repositories):
    rows = []
    for name, avatar, owners in groups:
        own = {repo: counts for repo, counts in repositories.items() if repo.split("/")[0] in owners}
        if own:
            logo = f'<img src="https://avatars.githubusercontent.com/u/{avatar}?s=96&v=4" width="48" height="48" alt="{escape(name)} logo">'
            cells = [links(own, state, owners[0]) or "-" for state in ("MERGED", "OPEN")]
            rows.append((-total(own, "MERGED"), -total(own, "OPEN"), name.lower(), f"| {logo}<br>**{name}** | {cells[0]} | {cells[1]} |"))
    return "\n".join([f"| {heading} | Merged | In review |", "| :---: | --- | --- |", *(row for *_, row in sorted(rows))])


def render(repositories, today):
    grouped = {owner for _, _, owners in COMPANIES + COMMUNITIES for owner in owners}
    others = {repo: counts for repo, counts in repositories.items()
              if repo.split("/")[0] not in grouped | DESCRIBED_ELSEWHERE}
    search = f"https://github.com/search?type=pullrequests&q=is%3Apr+is%3Apublic+author%3A{ACCOUNT}+-user%3A{ACCOUNT}+is%3A"
    as_of = f"{today:%B} {today.day}, {today.year}"
    return f"""Across public repositories owned by others, {total(repositories, "MERGED")} of my pull requests were merged as of {as_of}, and {total(repositories, "OPEN")} more are in review. A number in brackets counts the pull requests in that repository. [Merged]({search}merged) · [In review]({search}open)

### Companies

{table("Company", COMPANIES, repositories)}

### Foundations and communities

{table("Community", COMMUNITIES, repositories)}

### More open-source projects

**Merged.** {links(others, "MERGED")}

**In review.** {links(others, "OPEN")}"""


def replace_section(readme, section):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(END) < readme.index(START):
        raise ValueError("Expected one ordered pair of contributed-repositories markers in the README")
    before, rest = readme.split(START)
    return f"{before}{START}\n{section}\n{END}{rest.split(END)[1]}"


def main():
    section = render(count_by_repository(fetch_pull_requests()), date.today())
    README.write_text(replace_section(README.read_text(encoding="utf-8"), section), encoding="utf-8")


if __name__ == "__main__":
    main()
