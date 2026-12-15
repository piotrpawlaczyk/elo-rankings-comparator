from datetime import date as Date, timedelta
import pandas as pd

from parse.ratings_common import TeamRatingsData
from parse.utils import slugify, to_date

DEFAULT_CSV_PATH = "data/clubelo-club-rankings.csv"


def load_clubelo_csv_by_countries(country_codes: list[str], start_date: Date | str,
                                  end_date: Date | str, level: int | None = 1,
                                  csv_path: str = DEFAULT_CSV_PATH,
                                  lookback_days: int = 7) -> dict[str, list[TeamRatingsData]]:
    start = to_date(start_date)
    end = to_date(end_date)
    if start > end:
        raise ValueError("start_date cannot be after end_date")

    codes_set = set(country_codes)
    result: dict[str, list[TeamRatingsData]] = {code: [] for code in country_codes}

    df = pd.read_csv(csv_path, low_memory=False)
    df = df.dropna(subset=["Club", "Country", "Elo", "date"]).copy()
    df = df[df["Country"].isin(codes_set)]
    if df.empty:
        return result

    df["date"] = pd.to_datetime(df["date"]).dt.date
    df = df.sort_values("updated_at").drop_duplicates(subset=["Club", "Country", "date"], keep="last")
    window_start = start - timedelta(days=lookback_days)

    for code in country_codes:
        cdf = df[df["Country"] == code]
        if cdf.empty:
            continue

        in_window = cdf[(cdf["date"] >= start) & (cdf["date"] <= end)]
        if level is not None:
            dominant_level = in_window.groupby("Club")["Level"].agg(lambda s: s.mode().iloc[0])
            active_clubs = set(dominant_level[dominant_level == level].index)
        else:
            active_clubs = set(in_window["Club"].unique())

        if not active_clubs:
            continue

        filtered = cdf[
            cdf["Club"].isin(active_clubs)
            & (cdf["date"] >= window_start)
            & (cdf["date"] <= end)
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
                    meta=code,
                )
            )
        clubs.sort(key=lambda c: c.external_name)
        result[code] = clubs

    return result


def load_clubelo_csv(country_code: str, start_date: Date | str, end_date: Date | str,
                     level: int | None = 1, csv_path: str = DEFAULT_CSV_PATH,
                     lookback_days: int = 7) -> list[TeamRatingsData]:
    return load_clubelo_csv_by_countries(
        [country_code], start_date, end_date, level=level, csv_path=csv_path, lookback_days=lookback_days,
    )[country_code]
