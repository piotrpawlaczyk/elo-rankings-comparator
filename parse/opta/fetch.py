from datetime import date as Date, timedelta
import pandas as pd

from parse.ratings_common import TeamRatingsData
from parse.utils import to_date

DEFAULT_CSV_PATH = "data/opta-club-rankings.csv"


def load_opta_csv(start_date: Date | str, end_date: Date | str,
                  csv_path: str = DEFAULT_CSV_PATH,
                  lookback_days: int = 7) -> list[TeamRatingsData]:
    start = to_date(start_date)
    end = to_date(end_date)
    if start > end:
        raise ValueError("start_date cannot be after end_date")

    df = pd.read_csv(
        csv_path,
        usecols=["rank", "team", "rating", "id", "date", "updated_at"],
        low_memory=False,
    )
    df = df.dropna(subset=["id", "team", "rating", "date"]).copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df["rank"] = pd.to_numeric(df["rank"], errors="coerce")
    df = df.dropna(subset=["date", "rating"])

    window_start = start - timedelta(days=lookback_days)
    df = df[(df["date"] >= window_start) & (df["date"] <= end)]
    if df.empty:
        return []

    df = df.sort_values("updated_at").drop_duplicates(subset=["id", "date"], keep="last")

    clubs: list[TeamRatingsData] = []
    for opta_id, group in df.groupby("id"):
        group = group.sort_values("date")
        ratings = [(row.date, float(row.rating)) for row in group.itertuples(index=False)]
        last_name = str(group["team"].iloc[-1])
        last_rating = ratings[-1][1]
        min_rank_val = group["rank"].min()
        best_rank = float(min_rank_val) if pd.notna(min_rank_val) else None
        meta = (
            f"best_rank=#{int(best_rank)}, rating={last_rating:.1f}"
            if best_rank is not None
            else f"rating={last_rating:.1f}"
        )
        clubs.append(
            TeamRatingsData(
                external_id=str(opta_id),
                external_name=last_name,
                ratings=ratings,
                meta=meta,
                rank=best_rank,
            )
        )

    return clubs
