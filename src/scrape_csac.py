import re
import time
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import pandas as pd
from unidecode import unidecode

BASE = "https://www.mmafighting.com"

# Path slugs for verified CSAC fight-night weight articles
ARTICLE_SLUGS = [
    "/ufc/511839/ufc-331-fight-night-weights-joshua-van-gained-over-20-pounds-for-his-title-fight-against-alexandre-pantoja",
    "/ufc/506861/ufc-sacramento-fight-night-weights-gregory-rodrigues-only-weighed-just-2-pounds-more-than-anthony-hernandez",
    "/2025/1/21/24348786/ufc-311-fight-night-weights-renato-moicano-gained-over-26-pounds-to-outweigh-islam-makhachev",
    "/2022/8/15/23306910/ufc-san-diego-fight-night-weights-tyson-nam-biggest-gainer-csac-to-recommend-move-up",
    "/2022/1/25/22901356/ufc-270-fight-night-weights-deiveson-figueiredo-gained-over-19-pounds-in-24-hours",
    "/2018/8/6/17655020/ufc-227-fight-night-weights-all-but-six-fighters-come-in-over-csac-regulations",
    "/pfl/497012/pfl-san-diego-fight-night-weights-a-j-mckee-gains-over-25-pounds-for-his-main-event-fight",
    "/2024/9/12/24242674/bellator-san-diego-fight-night-weights-usman-nurmagomedov-alexander-shabliy-pack-on-nearly-20-pounds",
    "/2023/10/9/23910036/bellator-300-fight-night-weights-four-fighters-gain-more-than-20-pounds",
    "/2023/2/13/23597961/bellator-290-fight-night-weights-henry-corrales-leads-with-26-6-pound-overnight-weight-gain",
    "/2019/10/1/20893873/csac-8-athletes-broke-weight-gain-rules-at-bellator-228-including-five-grand-prix-fighters",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

COLUMNS = [
    "source_title",
    "fighter_raw",
    "fighter_norm",
    "weigh_in_lbs",
    "cage_weight_lbs",
    "regain_lbs",
    "regain_pct",
    "csac_10pct_flag",
]

def normalize_name(name: str) -> str:
    clean = unidecode(name).lower().strip()
    clean = re.sub(r"[^a-z\s]", "", clean)
    return re.sub(r"\s+", " ", clean)

def discover_more_articles(seed_urls: list[str]) -> list[str]:
    """Queries MMA Fighting search to pick up any extra fight-night weight articles."""
    urls = set(seed_urls)
    for page in [1, 2]:
        search_url = f"{BASE}/?s=fight+night+weights+CSAC&paged={page}"
        try:
            resp = requests.get(search_url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "fight-night-weights" in href:
                    full_url = href if href.startswith("http") else f"{BASE}{href}"
                    urls.add(full_url.split("?")[0])
        except requests.RequestException as e:
            print(f"[WARN] Search page {page} skipped: {e}")
    return sorted(urls)

def parse_article(url: str) -> list[dict]:
    records = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[WARN] Failed to fetch {url}: {e}")
        return records

    soup = BeautifulSoup(resp.text, "lxml")
    title = soup.find("h1").get_text(strip=True) if soup.find("h1") else url

    # Matches BOTH "Fighter: 155 to 178" AND "Fighter (155 pounds to 178 pounds)"
    pattern = re.compile(
        r"([A-Z][a-zA-Z\.\'\-\s]+?)\s*(?::|\()\s*(\d{2,3}(?:\.\d+)?)\s*(?:lbs\.?|pounds)?\s*to\s*(\d{2,3}(?:\.\d+)?)",
    )

    for tag in soup.find_all(["li", "p"]):
        text = tag.get_text(" ", strip=True)
        # Strip leading "def." or "vs." when two fighters share a line
        for segment in re.split(r"\b(?:def\.|vs\.)\b", text):
            match = pattern.search(segment)
            if match:
                raw_name = match.group(1).strip(" -–•*")
                if len(raw_name.split()) > 4 or len(raw_name) < 4:
                    continue

                weigh_in = float(match.group(2))
                cage_weight = float(match.group(3))

                if 105 <= weigh_in <= 266 and (weigh_in - 5) <= cage_weight <= 300:
                    regain_lbs = round(cage_weight - weigh_in, 2)
                    regain_pct = round((regain_lbs / weigh_in) * 100, 2)
                    records.append({
                        "source_title": title,
                        "fighter_raw": raw_name,
                        "fighter_norm": normalize_name(raw_name),
                        "weigh_in_lbs": weigh_in,
                        "cage_weight_lbs": cage_weight,
                        "regain_lbs": regain_lbs,
                        "regain_pct": regain_pct,
                        "csac_10pct_flag": int(regain_pct >= 10.0),
                    })
    return records

def run_scraper(output_path: str = "data/raw/csac_weights.csv") -> pd.DataFrame:
    seed_urls = [f"{BASE}{slug}" for slug in ARTICLE_SLUGS]
    urls = discover_more_articles(seed_urls)
    all_rows = []

    for url in urls:
        print(f"Scraping: {url}")
        rows = parse_article(url)
        print(f"  -> Found {len(rows)} fighter weight records")
        all_rows.extend(rows)
        time.sleep(1.2)

    df = pd.DataFrame(all_rows, columns=COLUMNS).drop_duplicates(
        subset=["source_title", "fighter_norm"]
    )
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Saved {len(df)} total CSAC records to {output_path}")
    return df

if __name__ == "__main__":
    run_scraper()
