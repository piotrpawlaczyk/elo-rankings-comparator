from bisect import bisect_right
from dataclasses import dataclass
from datetime import date as Date

from sqlalchemy.orm import Session

from parse import db


@dataclass
class TeamRatingsData:
    external_id: str
    external_name: str
    ratings: list[tuple[Date, float]]
    meta: str = ""
    rank: float | None = None


def find_rating_for_date(ratings: list[tuple[Date, float]], match_date: Date,
                         max_age_days: int = 7) -> float | None:
    if not ratings:
        return None
    dates = [d for d, _ in ratings]
    idx = bisect_right(dates, match_date) - 1
    if idx < 0:
        return None
    rating_date, elo_value = ratings[idx]
    if (match_date - rating_date).days > max_age_days:
        return None
    return elo_value


def save_ratings_for_matches(session: Session, provider_id: int,
                             mapped_items: list[tuple[int, TeamRatingsData]],
                             start_date: Date, end_date: Date,
                             max_age_days: int = 7) -> tuple[int, int]:
    saved_elos = 0
    missing_matches = 0

    for team_id, item in mapped_items:
        match_dates = db.get_team_match_dates(session, team_id, start_date, end_date)
        for match_date in match_dates:
            elo_value = find_rating_for_date(item.ratings, match_date, max_age_days=max_age_days)
            if elo_value is None:
                missing_matches += 1
                continue
            db.get_or_create_team_elo(session, team_id, provider_id, match_date, elo_value)
            saved_elos += 1

    return saved_elos, missing_matches
