from datetime import date as Date

from parse import db, matcher
from parse.clubELO.fetch import DEFAULT_CSV_PATH, load_clubelo_csv_by_countries
from parse.ratings_common import save_ratings_for_matches
from parse.utils import to_date

PROVIDER = "clubelo"
DEFAULT_SEASON_START = Date(2025, 7, 1)
DEFAULT_SEASON_END = Date(2026, 6, 30)


def parse(country_codes: str | list[str], start_date: Date | str = DEFAULT_SEASON_START,
          end_date: Date | str = DEFAULT_SEASON_END, level: int | None = 1,
          csv_path: str = DEFAULT_CSV_PATH, max_age_days: int = 7) -> None:
    codes = [country_codes] if isinstance(country_codes, str) else list(country_codes)
    start = to_date(start_date)
    end = to_date(end_date)

    by_country = load_clubelo_csv_by_countries(
        codes, start, end, level=level, csv_path=csv_path, lookback_days=max_age_days,
    )

    with db.get_session() as session:
        with session.begin():
            provider = db.get_or_create_elo_provider(session, PROVIDER)

            for country_code in codes:
                club_items = by_country.get(country_code, [])
                if not club_items:
                    print(f"[clubelo] Brak rekordow w CSV dla kraju={country_code}, {start}..{end}.")
                    continue

                country_id = matcher.match_country(session, provider.id, country_code, country_code)
                if country_id is None:
                    print(f"[clubelo] Kraj {country_code!r} nie zostal znaleziony w bazie -> pomijam.")
                    continue

                db_teams = db.get_teams_by_country(session, country_id)
                external_pairs = [(item.external_id, item.external_name) for item in club_items]
                mapping = matcher.match_teams(
                    session,
                    provider.id,
                    external_pairs,
                    db_teams,
                    fk_country=country_id,
                    provider_name=PROVIDER,
                )

                mapped_items = [
                    (team_id, item)
                    for item in club_items
                    if (team_id := mapping.get(item.external_id)) is not None
                ]
                saved_elos, missing_matches = save_ratings_for_matches(
                    session, provider.id, mapped_items, start, end, max_age_days=max_age_days,
                )
                print(
                    f"[clubelo] {country_code} ({start}..{end}): "
                    f"zmapowane={len(mapped_items)}/{len(club_items)}, "
                    f"zapisane team_elo={saved_elos}, brakujace dni meczowe={missing_matches}"
                )
