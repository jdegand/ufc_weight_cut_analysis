import re
from pathlib import Path
import numpy as np
import pandas as pd
from unidecode import unidecode

# Standard UFC weight class limits (in lbs)
DIVISION_LIMITS = {
    "Women's Strawweight": 115,
    "Women's Flyweight": 125,
    "Flyweight": 125,
    "Women's Bantamweight": 135,
    "Bantamweight": 135,
    "Women's Featherweight": 145,
    "Featherweight": 145,
    "Lightweight": 155,
    "Welterweight": 170,
    "Middleweight": 185,
    "Light Heavyweight": 205,
    "Heavyweight": 265,
}

def normalize_name(name: str) -> str:
    if pd.isna(name):
        return ""
    clean = unidecode(str(name)).lower().strip()
    clean = re.sub(r"[^a-z\s]", "", clean)
    return re.sub(r"\s+", " ", clean)

def american_odds_to_prob(odds: pd.Series) -> pd.Series:
    """Converts American betting odds (-150, +130) to implied win probability."""
    return np.where(
        odds < 0,
        (-odds) / (-odds + 100),
        100 / (odds + 100),
    )

def build_merged_dataset(
    ultimate_path: str = "data/raw/ultimate_ufc_dataset.csv",
    csac_path: str = "data/raw/csac_weights.csv",
    output_path: str = "data/processed/fighter_weight_cuts.csv",
) -> pd.DataFrame:
    df = pd.read_csv(ultimate_path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["fight_id"] = df.index

    # Reshape Red and Blue corners into long fighter-bout format (2 rows per fight)
    corners = []
    for side, opp in [("r", "b"), ("b", "r")]:
        sub = pd.DataFrame({
            "fight_id": df["fight_id"],
            "date": df["date"],
            "location": df["location"],
            "weight_class": df["weight_class"],
            "gender": df["gender"],
            "title_bout": df["title_bout"],
            "no_of_rounds": df["no_of_rounds"],
            "corner": side.upper(),
            "fighter": df[f"{side}_fighter"],
            "opponent": df[f"{opp}_fighter"],
            "won": (df["winner"].str.lower() == ("red" if side == "r" else "blue")).astype(int),
            "finish": df["finish"],
            "finish_round": df["finish_round"],
            "total_fight_time_secs": df["total_fight_time_secs"],
            "own_age": df[f"{side}_age"],
            "opp_age": df[f"{opp}_age"],
            "own_height_cms": df[f"{side}_height_cms"],
            "opp_height_cms": df[f"{opp}_height_cms"],
            "own_reach_cms": df[f"{side}_reach_cms"],
            "opp_reach_cms": df[f"{opp}_reach_cms"],
            "own_odds": df[f"{side}_odds"],
            "opp_odds": df[f"{opp}_odds"],
            "own_avg_sig_str_landed": df[f"{side}_avg_sig_str_landed"],
        })
        corners.append(sub)

    long_df = pd.concat(corners, ignore_index=True)
    long_df["fighter_norm"] = long_df["fighter"].apply(normalize_name)
    long_df["division_limit"] = long_df["weight_class"].map(DIVISION_LIMITS)

    # Exclude Heavyweight and Catchweight for standardized weight-cut analysis
    long_df = long_df[
        long_df["division_limit"].notna() & (long_df["weight_class"] != "Heavyweight")
    ].copy()

    # 1. Anthropometric Frame Size Proxy: average of Height & Reach standardized per division
    long_df["frame_raw"] = (long_df["own_height_cms"] + long_df["own_reach_cms"]) / 2.0
    div_stats = long_df.groupby("weight_class")["frame_raw"].transform
    long_df["own_frame_z"] = (long_df["frame_raw"] - div_stats("mean")) / div_stats("std")

    long_df["opp_frame_raw"] = (long_df["opp_height_cms"] + long_df["opp_reach_cms"]) / 2.0
    opp_stats = long_df.groupby("weight_class")["opp_frame_raw"].transform
    long_df["opp_frame_z"] = (long_df["opp_frame_raw"] - opp_stats("mean")) / opp_stats("std")

    long_df["frame_z_diff"] = long_df["own_frame_z"] - long_df["opp_frame_z"]
    long_df["age_diff"] = long_df["own_age"] - long_df["opp_age"]
    long_df["own_implied_prob"] = american_odds_to_prob(long_df["own_odds"])

    # 2. Longitudinal Division-Drop Flag (did fighter drop to a lighter weight class?)
    long_df = long_df.sort_values(["fighter_norm", "date"]).reset_index(drop=True)
    long_df["prev_division_limit"] = long_df.groupby("fighter_norm")["division_limit"].shift(1)
    long_df["dropped_down"] = (
        (long_df["division_limit"] < long_df["prev_division_limit"])
        & long_df["prev_division_limit"].notna()
    ).astype(int)

    # 3. Survival Analysis Columns (Time-to-Finish Loss)
    is_ko_or_sub = long_df["finish"].isin(["KO/TKO", "SUB"])
    long_df["event_finished_loss"] = ((long_df["won"] == 0) & is_ko_or_sub).astype(int)
    long_df["event_ko_loss"] = ((long_df["won"] == 0) & (long_df["finish"] == "KO/TKO")).astype(int)

    # 4. Merge Scraped CSAC Fight-Night Weights (California cards)
    if Path(csac_path).exists():
        try:
            csac = pd.read_csv(csac_path)
        except pd.errors.EmptyDataError:
            csac = pd.DataFrame()

        if not csac.empty:
            csac_dedup = (
                csac.groupby("fighter_norm", as_index=False)
                .agg({
                    "weigh_in_lbs": "mean",
                    "cage_weight_lbs": "mean",
                    "regain_lbs": "mean",
                    "regain_pct": "mean",
                })
            )
            csac_dedup["csac_10pct_flag"] = (csac_dedup["regain_pct"] >= 10.0).astype(int)
            long_df = long_df.merge(csac_dedup, on="fighter_norm", how="left")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    long_df.to_csv(output_path, index=False)
    unique_csac = long_df.loc[long_df["regain_pct"].notna(), "fighter_norm"].nunique()
    print(
        f"Processed dataset saved to {output_path} "
        f"({len(long_df):,} fighter-bouts | {unique_csac} matched CSAC fighters)"
    )
    return long_df

if __name__ == "__main__":
    build_merged_dataset()
