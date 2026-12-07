from datetime import date as Date, timedelta
import pandas as pd

from parse.ratings_common import TeamRatingsData
from parse.utils import slugify, to_date

DEFAULT_CSV_PATH = "data/clubelo-club-rankings.csv"


def load_clubelo_csv(country_code: str, start_date: Date | str, end_date: Date | str,
                     level: int | None = 1, csv_path: str = DEFAULT_CSV_PATH,
                     lookback_days: int = 7) -> list[TeamRatingsData]:
    start = to_date(start_date)
    end = to_date(end_date)
    if start > end:
        raise ValueError("start_date cannot be after end_date")

    df = pd.read_csv(csv_path, low_memory=False)
    df = df.dropna(subset=["Club", "Country", "Elo", "date"]).copy()
    df = df[df["Country"] == country_code]
    if df.empty:
        return []

    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.sort_values("updated_at").drop_duplicates(subset=["Club", "date"], keep="last")

    # Wyznaczamy kluby aktywne w zadanym zakresie i poziomie rozgrywkowym (wg dominujacego Level)
    in_window = df[(df["date"] >= start) & (df["date"] <= end)]
    if level is not None:
        dominant_level = in_window.groupby("Club")["Level"].agg(lambda s: s.mode().iloc[0])
        active_clubs = set(dominant_level[dominant_level == level].index)
    else:
        active_clubs = set(in_window["Club"].unique())

    if not active_clubs:
        return []

    # Pobieramy wszystkie wpisy wybranych klubow z malym zapasem przed start_date
    window_start = start - timedelta(days=lookback_days)
    filtered = df[
        df["Club"].isin(active_clubs)
        & (df["date"] >= window_start)
        & (df["date"] <= end)
    ]

    clubs: list[TeamRatingsData] = []
    for club_name, group in filtered.groupby("Club"):
        group = group.sort_values("date")
        ratings = [(row.date, float(row.Elo)) for row in group.itertuples(index=False)]
        clubs.append(
            TeamRatingsData(
                external_id=slugify(str(club_name)),
                external_name=str(club_name),
                ratings=ratings,
                meta=country_code,
            )
        )

    clubs.sort(key=lambda c: c.external_name)
    return clubs
