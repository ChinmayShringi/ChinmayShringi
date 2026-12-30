#!/usr/bin/env python3
"""Draw the quote card, the joke card and the contact banners of the README.

They have no viewBox, so their text keeps its size and wraps at every width, also on a phone.
"""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
SECONDS = 9
FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'

QUOTES = [
    ("The purpose of software engineering is to control complexity, not to create it.", "Pamela Zave"),
    ("Code is like humor. When you have to explain it, it's bad.", "Cory House"),
    ("The purpose of computing is insight, not numbers.", "Richard Hamming"),
    ("The only way to do great work is to love what you do.", "Steve Jobs"),
    ("One must assume that there will be lots of bugs, and plan an orderly procedure for snaking them out.", "Fred Brooks"),
]
JOKES = [
    ("Why does the Docker container fail?", "So that Kubernetes can start it again."),
    ("What did the process say after working in an infinite loop all day?", "I need a break."),
    ("How did the developer announce their engagement?", "They returned true!"),
    ("Why couldn't the user update a file on a shared server?", "They didn't have the write permissions."),
    ("What did the psychic say to the developers?", "I see dev people."),
]
# File name, title, detail, color, icon drawn in a 36 by 36 tile.
CONTACTS = [
    ("email", "Email", "cs7810@nyu.edu", "#ea4335",
     '<rect x="8" y="11" width="20" height="14" rx="2"/><path d="M8.5 12.5 18 19.5 27.5 12.5"/>'),
    ("linkedin", "LinkedIn", "in/chinmay-shringi", "#0a66c2",
     '<text x="18" y="25" text-anchor="middle" font-size="20" font-weight="700" fill="#fff" stroke="none">in</text>'),
    ("portfolio", "Portfolio", "chinmayshringi.web.app", "#ff5722",
     '<circle cx="18" cy="18" r="10"/><ellipse cx="18" cy="18" rx="4.5" ry="10"/><path d="M8 18h20"/>'),
    ("question", "Ask a question", "GitHub Discussions", "#8957e5",
     '<path d="M9 10h18a1.5 1.5 0 0 1 1.5 1.5v10A1.5 1.5 0 0 1 27 23H17l-5 4.5V23H9a1.5 1.5 0 0 1-1.5-1.5v-10A1.5 1.5 0 0 1 9 10z"/><path d="M13 16.5h10"/>'),
]

SLIDES = """<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="176" role="img" aria-labelledby="title">
  <title id="title">{title}</title>
  <style>
    .card {{ position: relative; height: 176px; font-family: {font}; }}
    .label {{ position: absolute; top: 16px; left: 24px; color: {color}; font-size: 14px; font-weight: 600; }}
    .slide {{ position: absolute; top: 48px; left: 24px; right: 20px; opacity: 0; animation: show {total}s infinite; }}
    .slide p {{ margin: 0 0 8px; color: #f0f6fc; font-size: 17px; line-height: 1.4; }}
    .slide .second {{ color: #9198a1; font-size: 15px; }}
{delays}
    @keyframes show {{ 0% {{ opacity: 0; }} {fade_in:.1f}%, {hold:.1f}% {{ opacity: 1; }} {fade_out:.1f}%, 100% {{ opacity: 0; }} }}
    @media (max-width: 330px) {{ .slide p {{ font-size: 15px; }} .slide .second {{ font-size: 14px; }} }}
    @media (prefers-reduced-motion: reduce) {{ .slide {{ animation: none; }} .s0 {{ opacity: 1; }} }}
  </style>
  <rect width="100%" height="176" fill="#161b22"/>
  <rect width="5" height="176" fill="{color}"/>
  <foreignObject width="100%" height="176">
    <div xmlns="http://www.w3.org/1999/xhtml" class="card">
      <div class="label">{title}</div>
{slides}
    </div>
  </foreignObject>
</svg>
"""

CONTACT = """<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="56" role="img" aria-labelledby="title">
  <title id="title">{title}: {detail}</title>
  <style>
    text {{ font-family: {font}; }}
    .name {{ fill: #f0f6fc; font-size: 16px; font-weight: 600; }}
    .detail {{ fill: #9198a1; font-size: 13px; }}
  </style>
  <rect width="100%" height="56" fill="#161b22"/>
  <rect width="5" height="56" fill="{color}"/>
  <g transform="translate(20 10)" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">
    <rect width="36" height="36" rx="8" fill="{color}" stroke="none"/>
    {icon}
  </g>
  <text class="name" x="70" y="28" dominant-baseline="central">{title}</text>
  <text class="detail" x="100%" dx="-14" y="28" dominant-baseline="central" text-anchor="end">{detail}</text>
</svg>
"""


def slides(title, color, pairs):
    """A card that shows one pair of lines after another. Without motion it keeps the first one."""
    share = 100 / len(pairs)
    return SLIDES.format(
        title=escape(title), color=color, font=FONT, total=SECONDS * len(pairs),
        fade_in=share * 0.06, hold=share * 0.94, fade_out=share,
        delays="\n".join(f"    .s{index} {{ animation-delay: {index * SECONDS}s; }}" for index in range(len(pairs))),
        slides="\n".join(f'      <div class="slide s{index}"><p>{escape(first, quote=False)}</p><p class="second">{escape(second, quote=False)}</p></div>'
                         for index, (first, second) in enumerate(pairs)))


def files():
    cards = {
        "card-quote.svg": slides("Dev quote of the day", "#f85d7f", QUOTES),
        "card-joke.svg": slides("Random dev joke", "#f8d866", JOKES),
    }
    return cards | {f"contact-{name}.svg": CONTACT.format(title=title, detail=detail, color=color, icon=icon, font=FONT)
                    for name, title, detail, color, icon in CONTACTS}


if __name__ == "__main__":
    for file_name, svg in files().items():
        (OUT / file_name).write_text(svg, encoding="utf-8")
