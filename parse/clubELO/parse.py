from datetime import date as Date

from parse import db, matcher
from parse.clubELO.fetch import DEFAULT_CSV_PATH, load_clubelo_csv
from parse.ratings_common import TeamRatingsData, save_ratings_for_matches
from parse.utils import to_date

PROVIDER = "clubelo"
DEFAULT_SEASON_START = Date(2025, 7, 1)
DEFAULT_SEASON_END = Date(2026, 6, 30)


def parse(country_code: str, start_date: Date | str = DEFAULT_SEASON_START,
          end_date: Date | str = DEFAULT_SEASON_END, level: int | None = 1,
          csv_path: str = DEFAULT_CSV_PATH, max_age_days: int = 7,
          interactive: bool = True) -> None:
    start = to_date(start_date)
    end = to_date(end_date)

    club_items: list[TeamRatingsData] = load_clubelo_csv(
        country_code, start, end, level=level, csv_path=csv_path, lookback_days=max_age_days,
    )
    if not club_items:
        print(f"[clubelo] Brak rekordow w CSV dla kraju={country_code}, {start}..{end}.")
        return

    with db.get_session() as session:
        with session.begin():
            provider = db.get_or_create_elo_provider(session, PROVIDER)

            # 1. Dopasowanie kraju (brak w bazie -> None i lecimy dalej)
            country_id = matcher.match_country(session, provider.id, country_code, country_code)
            if country_id is None:
                print(f"[clubelo] Kraj {country_code!r} nie zostal znaleziony w bazie -> pomijam.")
                return

            # 2. Dopasowanie nowych rekordow ClubElo do druzyn z bazy w tym kraju
            db_teams = db.get_teams_by_country(session, country_id)
            external_pairs = [(item.external_id, item.external_name) for item in club_items]
            mapping = matcher.match_teams(
                session,
                provider.id,
                external_pairs,
                db_teams,
                fk_country=country_id,
                interactive=interactive,
                provider_name=PROVIDER,
            )

            # 3. Zapis elo dla dni meczowych kazdej dopasowanej druzyny
            mapped_items = [
                (mapping[item.external_id], item)
                for item in club_items
                if mapping.get(item.external_id) is not None
            ]
            saved_elos, missing_matches = save_ratings_for_matches(
                session, provider.id, mapped_items, start, end, max_age_days=max_age_days,
            )

    print(
        f"[clubelo] {country_code} ({start}..{end}): "
        f"zmapowane={len(mapped_items)}/{len(club_items)}, "
        f"zapisane team_elo={saved_elos}, brakujace dni meczowe={missing_matches}"
    )


def parsePremierLeague(start_date: Date | str = DEFAULT_SEASON_START,
                       end_date: Date | str = DEFAULT_SEASON_END,
                       interactive: bool = True) -> None:
    return parse("ENG", start_date, end_date, level=1, interactive=interactive)
