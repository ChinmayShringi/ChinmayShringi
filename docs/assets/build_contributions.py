"""Refresh the README wall of contributed repositories and its logo tiles, using an authenticated GitHub CLI.

GitHub removes styles and scripts from a README. The tiles are therefore animated SVG files, and
the text shown when hovering a repository comes from the title attribute of its link.
"""

from base64 import b64encode
from collections import defaultdict
from datetime import date
from html import escape
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote
from urllib.request import urlopen


ACCOUNT = "ChinmayShringi"
OUT = Path(__file__).resolve().parent
README = OUT.parents[1] / "README.md"
START = "<!-- contributed-repositories:start -->"
END = "<!-- contributed-repositories:end -->"

# Name, GitHub avatar id for the logo, GitHub owners.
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

# Repository names that say nothing without their owner.
GENERIC_NAMES = {"cli", "js-sdk", "js-sdk-contrib", "mcp-server", "openapi", "rust-sdk-contrib", "sidecar", "test", "tools"}
FULL_WIDTH_FROM = 5  # A group with this many repositories gets a row of its own.
CARDS_PER_ROW = 3
GRID = 6  # Table columns. One, two or three cards can share them evenly.
TOOLTIP_TITLES = 3

QUERY = """query($endCursor: String) { user(login: "%s") { pullRequests(first: 100, after: $endCursor) {
  pageInfo { hasNextPage endCursor }
  nodes { title state repository { nameWithOwner isPrivate } } } } }""" % ACCOUNT

TILE = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="96" height="96" viewBox="0 0 96 96" role="img" aria-labelledby="title">
  <title id="title">{name}</title>
  <style>
    .corner {{ fill: none; stroke: #6e7681; stroke-width: 2.5; stroke-linecap: round; animation: focus 9s {delay:.2f}s infinite; }}
    .logo {{ transform-origin: 48px 48px; animation: lift 9s {delay:.2f}s infinite; }}
    @keyframes focus {{ 0%, 12%, 100% {{ stroke: #6e7681; transform: none; }} 3%, 8% {{ stroke: #f85d7f; transform: translate(var(--x), var(--y)); }} }}
    @keyframes lift {{ 0%, 12%, 100% {{ transform: none; }} 3%, 8% {{ transform: scale(1.07); }} }}
    @media (prefers-reduced-motion: reduce) {{ .corner, .logo {{ animation: none; }} }}
  </style>
  <clipPath id="round"><rect x="18" y="18" width="60" height="60" rx="13"/></clipPath>
  <g class="logo" clip-path="url(#round)">
    <rect x="18" y="18" width="60" height="60" fill="#fff"/>
    <image x="18" y="18" width="60" height="60" xlink:href="data:{kind};base64,{data}"/>
  </g>
  <path class="corner" style="--x:4px;--y:4px" d="M4 16V8a4 4 0 0 1 4-4h8"/>
  <path class="corner" style="--x:-4px;--y:4px" d="M80 4h8a4 4 0 0 1 4 4v8"/>
  <path class="corner" style="--x:-4px;--y:-4px" d="M92 80v8a4 4 0 0 1-4 4h-8"/>
  <path class="corner" style="--x:4px;--y:-4px" d="M16 92H8a4 4 0 0 1-4-4v-8"/>
</svg>
"""


def fetch_pull_requests():
    result = subprocess.run(["gh", "api", "graphql", "--paginate", "--slurp", "-f", "query=" + QUERY],
                            capture_output=True, text=True, check=True)
    return [node for page in json.loads(result.stdout) for node in page["data"]["user"]["pullRequests"]["nodes"]]


def public_contributions(pull_requests):
    """Merged and open pull requests to public repositories of other owners, merged ones first."""
    kept = [pull_request for pull_request in pull_requests
            if not pull_request["repository"]["isPrivate"] and pull_request["state"] != "CLOSED"
            and owner_of(pull_request["repository"]["nameWithOwner"]).lower() != ACCOUNT.lower()]
    return sorted(kept, key=lambda pull_request: pull_request["state"] != "MERGED")


def titles_by_repository(pull_requests):
    titles = defaultdict(list)
    for pull_request in pull_requests:
        titles[pull_request["repository"]["nameWithOwner"]].append(pull_request["title"])
    return dict(titles)


def owner_of(repository):
    return repository.split("/")[0]


def tile_name(group):
    return "logo-" + re.sub(r"[^a-z0-9]+", "-", group.lower()) + ".svg"


def attribute(lines):
    return "&#10;".join(escape(line.replace(chr(0x2014), "-")) for line in lines)


def wrappable(label):
    """Let a long name break before a capital letter or after a slash or dot, as on a phone screen."""
    if max(map(len, label.split("-"))) <= 14:
        return escape(label)
    return re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[/.])", "&#8203;", escape(label))


def chip(repository, titles):
    short = repository.split("/")[1]
    label = repository if short in GENERIC_NAMES else short
    more = [f"and {len(titles) - TOOLTIP_TITLES} more"] if len(titles) > TOOLTIP_TITLES else []
    hint = attribute([repository, "", *("• " + title for title in titles[:TOOLTIP_TITLES]), *more])
    url = f"https://github.com/{repository}/pulls?q=is%3Apr+author%3A{ACCOUNT}"
    return label.lower(), f'<a href="{url}" title="{hint}"><code>{wrappable(label)}</code></a>'


def chips(repositories):
    return "\n".join(link for _, link in sorted(chip(*item) for item in repositories.items()))


def cell(name, owners, repositories, cards_in_row):
    count = f"{len(repositories)} repositories" if len(repositories) > 1 else "1 repository"
    query = quote(f"is:pr is:public author:{ACCOUNT} " + " ".join("org:" + owner for owner in owners))
    return f"""<td align="center" valign="top" width="{100 // cards_in_row}%" colspan="{GRID // cards_in_row}">
<a href="https://github.com/search?type=pullrequests&amp;q={query}" title="{escape(name)}: {count}"><img src="./docs/assets/{tile_name(name)}" width="72" alt="{escape(name)} logo"></a>
<br><b>{escape(name)}</b><br>
{chips(repositories)}
</td>"""


def wall(groups, repositories):
    """Large groups on rows of their own, then the others side by side. Every row is filled evenly."""
    found = [(name, owners, {repo: titles for repo, titles in repositories.items() if owner_of(repo) in owners})
             for name, _, owners in groups]
    found = sorted((group for group in found if group[2]), key=lambda group: (-len(group[2]), group[0].lower()))
    large = [group for group in found if len(group[2]) >= FULL_WIDTH_FROM]
    small = found[len(large):]
    rows = [[group] for group in large]
    rows += [small[start:start + CARDS_PER_ROW] for start in range(0, len(small), CARDS_PER_ROW)]
    cells = ["\n".join(cell(*group, len(row)) for group in row) for row in rows]
    return "<table>\n" + "\n".join(f"<tr>\n{row}\n</tr>" for row in cells) + "\n</table>"


def render(pull_requests, today):
    repositories = titles_by_repository(pull_requests)
    grouped = {owner for _, _, owners in COMPANIES + COMMUNITIES for owner in owners}
    others = {repo: titles for repo, titles in repositories.items()
              if owner_of(repo) not in grouped | DESCRIBED_ELSEWHERE}
    merged = sum(pull_request["state"] == "MERGED" for pull_request in pull_requests)
    search = f"https://github.com/search?type=pullrequests&amp;q=is%3Apr+is%3Apublic+is%3Amerged+author%3A{ACCOUNT}+-user%3A{ACCOUNT}"
    return f"""<div align="center">

Projects I have sent pull requests to, with <a href="{search}"><b>{merged} merged</b></a> as of {today:%B} {today.day}, {today.year}.
<br>Hover over a repository to see what I worked on, or click it to open the pull requests.

### 🏢 Companies

{wall(COMPANIES, repositories)}

### 🤝 Foundations and communities

{wall(COMMUNITIES, repositories)}

### 📦 More projects

{chips(others)}

</div>"""


def write_tiles():
    for groups in (COMPANIES, COMMUNITIES):
        for index, (name, avatar, _) in enumerate(groups):
            with urlopen(f"https://avatars.githubusercontent.com/u/{avatar}?s=120&v=4", timeout=20) as response:
                kind, data = response.headers["Content-Type"], b64encode(response.read()).decode()
            tile = TILE.format(name=escape(name), kind=kind, data=data, delay=0.6 * index)
            (OUT / tile_name(name)).write_text(tile, encoding="utf-8")


def replace_section(readme, section):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(END) < readme.index(START):
        raise ValueError("Expected one ordered pair of contributed-repositories markers in the README")
    before, rest = readme.split(START)
    return f"{before}{START}\n{section}\n{END}{rest.split(END)[1]}"


def main():
    write_tiles()
    section = render(public_contributions(fetch_pull_requests()), date.today())
    README.write_text(replace_section(README.read_text(encoding="utf-8"), section), encoding="utf-8")


if __name__ == "__main__":
    main()
