from datetime import date as Date

from parse import db, matcher
from parse.opta.fetch import DEFAULT_CSV_PATH, load_opta_csv
from parse.ratings_common import TeamRatingsData, save_ratings_for_matches
from parse.utils import to_date

PROVIDER = "opta"
DEFAULT_SEASON_START = Date(2025, 7, 1)
DEFAULT_SEASON_END = Date(2026, 6, 30)


def parse(league: str, start_date: Date | str = DEFAULT_SEASON_START,
          end_date: Date | str = DEFAULT_SEASON_END, csv_path: str = DEFAULT_CSV_PATH,
          max_age_days: int = 7, interactive: bool = True) -> None:
    start = to_date(start_date)
    end = to_date(end_date)

    opta_items: list[TeamRatingsData] = load_opta_csv(
        start, end, csv_path=csv_path, lookback_days=max_age_days,
    )
    if not opta_items:
        print(f"[opta] Brak rekordow w CSV dla zakresu {start}..{end}.")
        return

    items_by_id = {item.external_id: item for item in opta_items}

    with db.get_session() as session:
        with session.begin():
            provider = db.get_or_create_elo_provider(session, PROVIDER)

            # 1. Bierzemy tylko druzyny z bazy, ktore graly w danej lidze w tym zakresie dat
            db_teams = db.get_teams_in_competition(session, league, start, end)
            if not db_teams:
                print(f"[opta] Brak druzyn/meczow w bazie dla ligi={league!r}, {start}..{end}.")
                return

            # 2. Dopasowanie druzyn z bazy -> rekordy z Opty (bez provider_country)
            mapping = matcher.match_db_teams_to_external(
                session,
                provider.id,
                db_teams,
                opta_items,
                interactive=interactive,
                provider_name=PROVIDER,
            )

            # 3. Zapis ratingow na dni meczowe kazdej dopasowanej druzyny
            mapped_items = [
                (team.id, items_by_id[mapping[team.id]])
                for team in db_teams
                if mapping.get(team.id) is not None and mapping[team.id] in items_by_id
            ]
            saved_elos, missing_matches = save_ratings_for_matches(
                session, provider.id, mapped_items, start, end, max_age_days=max_age_days,
            )

    print(
        f"[opta] {league} ({start}..{end}): "
        f"zmapowane={len(mapped_items)}/{len(db_teams)}, "
        f"zapisane team_elo={saved_elos}, brakujace dni meczowe={missing_matches}"
    )


def parsePremierLeague(start_date: Date | str = DEFAULT_SEASON_START,
                       end_date: Date | str = DEFAULT_SEASON_END,
                       interactive: bool = True) -> None:
    return parse("Premier League", start_date, end_date, interactive=interactive)
