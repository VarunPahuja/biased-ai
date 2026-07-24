"""Fetches raw corpus source material from 19 verified URLs and saves clean .txt files.

Stage 1 tool only — does not create .meta.json files (created manually after review)
and does not run any extraction or LLM calls.
"""

import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
MIN_WORDS = 500
TIMEOUT_SECONDS = 30

SOURCES = [
    {"url": "https://paulgraham.com/ds.html", "target": "corpus/graham/graham_do_things_that_dont_scale.txt"},
    {"url": "https://paulgraham.com/startupmistakes.html", "target": "corpus/graham/graham_18_mistakes.txt"},
    {"url": "https://paulgraham.com/13sentences.html", "target": "corpus/graham/graham_13_sentences.txt"},
    {"url": "https://levels.io/deviance/", "target": "corpus/levels/levels_normalization_of_nondeviance.txt"},
    {"url": "https://levels.io/stripe-cheeky-pint-john-collison", "target": "corpus/levels/levels_cheeky_pint_transcript.txt"},
    {"url": "https://levels.io/how-to-build-bootstrapped-startup-without-funding", "target": "corpus/levels/levels_bootstrapped_without_funding.txt"},
    {"url": "https://yirenlu.com/blog/my-co-founder-and-i-broke-up-heres-a-post-mortem", "target": "corpus/lu/lu_cofounder_breakup_postmortem.txt"},
    {"url": "https://yirenlu.com/blog/building-a-technical-content-agency-2021", "target": "corpus/lu/lu_technical_content_agency.txt"},
    {"url": "https://buffer.com/resources/layoffs-and-moving-forward/", "target": "corpus/gascoigne/gascoigne_layoffs_2016.txt"},
    {"url": "https://joel.is/my-experience-with-burnout-as-a-startup-founder/", "target": "corpus/gascoigne/gascoigne_burnout.txt"},
    {"url": "https://businessofsoftware.org/talks/navigating-a-multi-year-decline-to-new-all-time-highs/", "target": "corpus/gascoigne/gascoigne_bos_talk.txt"},
    {"url": "https://saudhashmi.medium.com/why-and-how-my-first-startup-failed-cc60852c3861", "target": "corpus/hashmi/hashmi_cscult_failure.txt"},
    {"url": "https://saudhashmi.medium.com/essay-on-ideas-into-impact-d83428a746f0", "target": "corpus/hashmi/hashmi_ideas_into_impact.txt"},
    {"url": "https://medium.com/@maxim.zavadskiy/hesitation-killed-my-startup-fe31a3360b11", "target": "corpus/zavadskiy/zavadskiy_hesitation_killed_startup.txt"},
    {"url": "https://medium.com/@maxim.zavadskiy/what-startups-need-is-not-accelerators-402782cf8dfc", "target": "corpus/zavadskiy/zavadskiy_not_accelerators.txt"},
    {"url": "https://sparktoro.com/blog/misadventures-venture-capital-funding/", "target": "corpus/fishkin/fishkin_misadventures_vc_funding.txt"},
    {"url": "https://sparktoro.com/blog/im-ending-my-tenure-on-mozs-board-welcoming-tara-reed-and-asia-orangio/", "target": "corpus/fishkin/fishkin_ending_moz_board.txt"},
    {"url": "https://thebootstrappedfounder.com/from-founding-to-exit-in-two-years-the-feedbackpanda-story/", "target": "corpus/kahl/kahl_feedbackpanda_story.txt"},
    {"url": "https://thebootstrappedfounder.com/scalable-customer-service-for-bootstrappers/", "target": "corpus/kahl/kahl_scalable_customer_service.txt"},
]

NOISE_TAGS = ["script", "style", "nav", "header", "footer", "aside", "form", "iframe", "noscript"]


def _strip_noise(soup: BeautifulSoup) -> None:
    for tag_name in NOISE_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()


def _largest_by_text(tags) -> "any":
    best = None
    best_len = -1
    for tag in tags:
        length = len(tag.get_text(strip=True))
        if length > best_len:
            best = tag
            best_len = length
    return best


def extract_main_text(html: str, url: str) -> str:
    """Extracts the main article/post content from raw HTML, using a site-specific strategy."""
    soup = BeautifulSoup(html, "html.parser")
    _strip_noise(soup)

    node = None

    if "paulgraham.com" in url:
        tables = soup.find_all("table")
        if tables:
            node = _largest_by_text(tables)
    elif "medium.com" in url:
        node = soup.find("article")
    else:
        node = soup.find("article")
        if node is None:
            node = soup.find("main")
        if node is None:
            divs = soup.find_all("div")
            if divs:
                node = _largest_by_text(divs)

    if node is None:
        node = soup.body if soup.body is not None else soup

    return node.get_text(separator="\n")


def clean_text(raw: str) -> str:
    """Strips links/markdown link syntax from extracted text and collapses blank lines."""
    text = raw

    # Markdown links [text](url) -> text (must run before bare-URL stripping)
    text = re.sub(r"\[([^\]]+)\]\((?:[^)]+)\)", r"\1", text)

    # Bare URLs
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"www\.\S+", "", text)

    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)

    # Collapse 3+ newlines (i.e. 2+ blank lines) down to a single blank line
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    successes = 0
    warnings = 0
    failures: list[tuple[str, str]] = []

    with httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
        follow_redirects=True,
    ) as client:
        for source in SOURCES:
            url = source["url"]
            target_path = repo_root / source["target"]

            try:
                response = client.get(url)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                reason = str(exc) or exc.__class__.__name__
                print(f"FAILED | {url} | {reason}")
                failures.append((url, reason))
                continue

            raw_text = extract_main_text(response.text, url)
            cleaned = clean_text(raw_text)
            word_count = len(cleaned.split())

            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(cleaned, encoding="utf-8")

            status = "PASS" if word_count >= MIN_WORDS else "WARN"
            if status == "WARN":
                warnings += 1
            successes += 1

            preview = cleaned[:100].replace("\n", " ")
            print(f"{target_path} | words={word_count} | {status}")
            print(f"  preview: {preview!r}")

    print()
    print("=== Summary ===")
    print(f"Fetched successfully: {successes}")
    print(f"WARN (under {MIN_WORDS} words): {warnings}")
    print(f"FAILED: {len(failures)}")
    if failures:
        print("Failed URLs:")
        for url, reason in failures:
            print(f"  - {url} ({reason})")


if __name__ == "__main__":
    main()
