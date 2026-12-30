"""Refresh the README list of contributed repositories and its company banners, using an authenticated GitHub CLI.

GitHub removes styles and scripts from a README. The banners are therefore SVG files, and the text
shown when hovering a repository comes from the title attribute of its link.
"""

from base64 import b64encode
from collections import defaultdict
from datetime import date
from html import escape
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen


ACCOUNT = "ChinmayShringi"
OUT = Path(__file__).resolve().parent
README = OUT.parents[1] / "README.md"
START = "<!-- contributed-repositories:start -->"
END = "<!-- contributed-repositories:end -->"

# Name, banner color, GitHub avatar id for the logo, GitHub owners.
COMPANIES = (
    ("Google", "#4285f4", 1342004, ("google", "angular", "ChromeDevTools", "cloudspannerecosystem", "dart-lang", "firebase",
                         "golang", "google-ai-edge", "google-deepmind", "googleads", "googleapis", "GoogleChrome",
                         "GoogleChromeLabs", "GoogleCloudPlatform", "Kaggle")),
    ("NVIDIA", "#76b900", 1728152, ("NVIDIA", "ai-dynamo", "NVIDIA-NeMo", "NVlabs", "rapidsai")),
    ("Amazon Web Services", "#ff9900", 2232217, ("aws", "aws-controllers-k8s", "aws-powertools", "aws-samples", "awslabs", "cdklabs")),
    ("OpenAI", "#10a37f", 14957082, ("openai",)),
    ("Anthropic", "#d97757", 76263028, ("anthropics",)),
    ("Microsoft", "#00a4ef", 6154722, ("microsoft",)),
    ("GitHub", "#8b949e", 9919, ("github",)),
    ("AMD", "#ed1c24", 430818, ("amd",)),
    ("IBM", "#0f62fe", 1459110, ("IBM", "carbon-design-system")),
    ("Red Hat", "#ee0000", 33972111, ("RedHatOfficial", "quay", "redhat-developer")),
    ("Netflix", "#e50914", 913567, ("Netflix",)),
    ("Docker", "#1d63ed", 5429470, ("docker",)),
    ("LangChain", "#7fc8ff", 126733545, ("langchain-ai",)),
    ("Rapid7", "#e85e25", 1013671, ("rapid7",)),
)
# CNCF membership follows https://github.com/cncf/landscape/blob/master/landscape.yml
COMMUNITIES = (
    ("Cloud Native Computing Foundation", "#0086ff", 13455738, (
        "cncf", "cedar-policy", "cozystack", "dapr", "falcosecurity", "fluent", "hwameistor", "inspektor-gadget",
        "k8sgpt-ai", "kaito-project", "kubeflow", "kubescape", "open-feature", "oras-project", "oscal-compass",
        "projectcontour", "theupdateframework")),
    ("NYU Secure Systems Lab", "#8900e1", 9352491, ("secure-systems-lab", "Lind-Project")),
    ("Apache Software Foundation", "#d22128", 47359, ("apache",)),
    ("OWASP", "#5b8def", 155815, ("OWASP",)),
    ("Bazel Contrib", "#43a047", 91752542, ("bazel-contrib",)),
    ("OneBusAway", "#78aa36", 1428806, ("OneBusAway",)),
    ("D Language", "#b03931", 565913, ("dlang",)),
    ("SciML", "#9558b2", 21238080, ("SciML",)),
    ("JuliaAI", "#389826", 80715868, ("JuliaAI",)),
    ("dora-rs", "#8ab4f8", 99922143, ("dora-rs",)),
)
# Team and hackathon projects, which the README describes in its own tables.
DESCRIBED_ELSEWHERE = {"bblackheart013", "BMG2001nyu", "rahilsinghi", "sariyarizwan", "spotlight-security-ai", "zwangsyc"}

# Repository names that say nothing without their owner.
GENERIC_NAMES = {"cli", "js-sdk", "js-sdk-contrib", "mcp-server", "openapi", "rust-sdk-contrib", "sidecar", "test", "tools"}
TOOLTIP_TITLES = 3
SHOWN = 7  # a longer list shows its repositories with the most stars and opens on a click

QUERY = """query($endCursor: String) { user(login: "%s") { pullRequests(first: 100, after: $endCursor) {
  pageInfo { hasNextPage endCursor }
  nodes { title state repository { nameWithOwner isPrivate stargazerCount } } } } }""" % ACCOUNT

# Without a viewBox the banner keeps its height and text size at every width, so it also fits a phone.
BANNER = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="100%" height="56" role="img" aria-labelledby="title">
  <title id="title">{name}, {count}</title>
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    .name {{ fill: #f0f6fc; font-size: 19px; font-weight: 600; }}
    .count {{ fill: #9198a1; font-size: 14px; }}
    .glow {{ opacity: 0; animation: glow 9s {delay:.1f}s infinite; }}
    @keyframes glow {{ 0%, 14%, 100% {{ opacity: 0; }} 4%, 8% {{ opacity: 0.2; }} }}
    @media (max-width: 480px) {{ .count {{ display: none; }} .name {{ font-size: 14px; }} }}
    @media (prefers-reduced-motion: reduce) {{ .glow {{ animation: none; }} }}
  </style>
  <clipPath id="round"><rect x="20" y="10" width="36" height="36" rx="8"/></clipPath>
  <rect width="100%" height="56" fill="#161b22"/>
  <rect class="glow" width="100%" height="56" fill="{color}"/>
  <rect width="5" height="56" fill="{color}"/>
  <g clip-path="url(#round)">
    <rect x="20" y="10" width="36" height="36" fill="#fff"/>
    <image x="20" y="10" width="36" height="36" xlink:href="data:{kind};base64,{data}"/>
  </g>
  <text class="name" x="70" y="28" dominant-baseline="central">{name}</text>
  <text class="count" x="100%" dx="-18" y="28" dominant-baseline="central" text-anchor="end">{count}</text>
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


def stars_by_repository(pull_requests):
    return {pull_request["repository"]["nameWithOwner"]: pull_request["repository"]["stargazerCount"]
            for pull_request in pull_requests}


def owner_of(repository):
    return repository.split("/")[0]


def banner_name(group):
    return "banner-" + re.sub(r"[^a-z0-9]+", "-", group.lower()) + ".svg"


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


def expandable_chips(repositories, stars):
    """All repositories, or the best-known ones followed by a "+N more" that opens the rest."""
    if len(repositories) <= SHOWN + 2:
        return chips(repositories)
    known = sorted(repositories, key=lambda repo: (-stars[repo], repo.lower()))[:SHOWN]
    rest = {repo: titles for repo, titles in repositories.items() if repo not in known}
    return f"""{chips({repo: repositories[repo] for repo in known})}

{fold(f"<b>+{len(rest)} more</b>", chips(rest))}"""


def count_text(repositories):
    return f"{len(repositories)} repositories" if len(repositories) > 1 else "1 repository"


def in_groups(groups, repositories):
    """Each group with its repositories, the largest group first. Groups without any are left out."""
    found = [(group, {repo: titles for repo, titles in repositories.items() if owner_of(repo) in group[3]})
             for group in groups]
    return sorted((item for item in found if item[1]), key=lambda item: (-len(item[1]), item[0][0].lower()))


def fold(summary, content, is_open=False):
    return f"""<details{" open" if is_open else ""}><summary>{summary}</summary>
<br>

{content}

</details>"""


def banners(groups, repositories, stars, first_open=False):
    """One banner per group that opens its repositories. An open one starts with the best-known ones."""
    blocks = []
    for index, ((name, *_), own) in enumerate(in_groups(groups, repositories)):
        is_open = first_open and index == 0
        # GitHub links a plain image to its file, so a click would leave the page. It leaves a picture alone.
        banner = f'<picture><img src="./docs/assets/{banner_name(name)}" width="95%" height="56" align="absmiddle" alt="{escape(name)}, {count_text(own)}"></picture>'
        blocks.append(fold(banner, expandable_chips(own, stars) if is_open else chips(own), is_open))
    return "\n\n".join(blocks)


def render(pull_requests, today):
    repositories, stars = titles_by_repository(pull_requests), stars_by_repository(pull_requests)
    grouped = {owner for _, _, _, owners in COMPANIES + COMMUNITIES for owner in owners}
    others = {repo: titles for repo, titles in repositories.items()
              if owner_of(repo) not in grouped | DESCRIBED_ELSEWHERE}
    merged = sum(pull_request["state"] == "MERGED" for pull_request in pull_requests)
    search = f"https://github.com/search?type=pullrequests&amp;q=is%3Apr+is%3Apublic+is%3Amerged+author%3A{ACCOUNT}+-user%3A{ACCOUNT}"
    return f"""Projects I have sent pull requests to, with <a href="{search}"><b>{merged} merged</b></a> as of {today:%B} {today.day}, {today.year}.
<br>Click a heading or a company to open it. Hover over a repository to see what I worked on.

{fold("<h3>🏢 Companies</h3>", banners(COMPANIES, repositories, stars, first_open=True), is_open=True)}

{fold("<h3>🤝 Foundations and communities</h3>", banners(COMMUNITIES, repositories, stars))}

{fold("<h3>📦 More projects</h3>", chips(others))}"""


def write_banners(repositories):
    for groups in (COMPANIES, COMMUNITIES):
        for index, ((name, color, avatar, _), own) in enumerate(in_groups(groups, repositories)):
            with urlopen(f"https://avatars.githubusercontent.com/u/{avatar}?s=80&v=4", timeout=20) as response:
                kind, data = response.headers["Content-Type"], b64encode(response.read()).decode()
            banner = BANNER.format(name=escape(name), count=count_text(own), color=color, kind=kind, data=data, delay=0.6 * index)
            (OUT / banner_name(name)).write_text(banner, encoding="utf-8")


def replace_section(readme, section):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(END) < readme.index(START):
        raise ValueError("Expected one ordered pair of contributed-repositories markers in the README")
    before, rest = readme.split(START)
    return f"{before}{START}\n{section}\n{END}{rest.split(END)[1]}"


def main():
    pull_requests = public_contributions(fetch_pull_requests())
    write_banners(titles_by_repository(pull_requests))
    section = render(pull_requests, date.today())
    README.write_text(replace_section(README.read_text(encoding="utf-8"), section), encoding="utf-8")


if __name__ == "__main__":
    main()
