import argparse
from src.scrape_csac import run_scraper
from src.build_dataset import build_merged_dataset

def main():
    parser = argparse.ArgumentParser(description="MMA Weight-Cut Data Pipeline")
    parser.add_argument("--scrape", action="store_true", help="Re-scrape CSAC articles")
    args = parser.parse_args()

    if args.scrape:
        print("Step 1: Scraping CSAC fight-night weights...")
        run_scraper(output_path="data/raw/csac_weights.csv")
    else:
        print("Step 1: Using cached CSAC data (pass --scrape to refresh)...")

    print("Step 2: Merging ufcdata-py with CSAC weights & engineering features...")
    build_merged_dataset(
        csac_path="data/raw/csac_weights.csv",
        output_path="data/processed/fighter_weight_cuts.csv"
    )
    print("Pipeline complete. Ready for notebook analysis.")

if __name__ == "__main__":
    main()
