from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.schemes import Competition, Country, EloProvider, Match, ProviderTeam, Team, TeamElo
from parse import db


def _build_report(session: Session) -> None:
    providers = list(session.scalars(select(EloProvider).order_by(EloProvider.name)).all())
    competitions = list(session.scalars(select(Competition).order_by(Competition.name)).all())
    teams = {t.id: t for t in session.scalars(select(Team)).all()}
    matches = list(session.scalars(select(Match)).all())
    countries_count = len(session.scalars(select(Country.id)).all())

    elo_keys = set(
        session.execute(select(TeamElo.fk_elo_provider, TeamElo.fk_team, TeamElo.date)).all()
    )
    mapped_by_provider: dict[int, set[int]] = defaultdict(set)
    for prov_id, team_id in session.execute(
        select(ProviderTeam.fk_elo_provider, ProviderTeam.fk_team_id)
    ).all():
        mapped_by_provider[prov_id].add(team_id)

    print("\n================ RAPORT KOMPLETNOSCI BAZY ================")
    print(
        f"Kraje: {countries_count} | Druzyny: {len(teams)} | "
        f"Rozgrywki: {len(competitions)} | Mecze: {len(matches)} | "
        f"Wpisy team_elo: {len(elo_keys)}"
    )
    print("Dostawcy:", ", ".join(p.name for p in providers) or "(brak)")

    if not matches:
        print("Brak meczow w bazie.")
        return

    comp_names = {c.id: c.name for c in competitions}
    matches_by_comp: dict[int | None, list[Match]] = defaultdict(list)
    active_team_ids: set[int] = set()
    for m in matches:
        matches_by_comp[m.fk_competition].append(m)
        active_team_ids.add(m.fk_home_team)
        active_team_ids.add(m.fk_away_team)

    print("\n--- Pokrycie meczow przedmeczowym ratingiem (home + away) ---")
    for comp_id, comp_matches in sorted(
        matches_by_comp.items(),
        key=lambda x: comp_names.get(x[0], "") if x[0] is not None else "",
    ):
        name = comp_names.get(comp_id, "(brak ligi)") if comp_id is not None else "(brak ligi)"
        finished = [m for m in comp_matches if m.home_goals is not None and m.away_goals is not None]
        min_d = min(m.date for m in comp_matches)
        max_d = max(m.date for m in comp_matches)

        per_prov_str = []
        all_ok = 0
        for p in providers:
            ok = sum(
                1 for m in finished
                if (p.id, m.fk_home_team, m.date) in elo_keys
                and (p.id, m.fk_away_team, m.date) in elo_keys
            )
            pct = (100.0 * ok / len(finished)) if finished else 0.0
            per_prov_str.append(f"{p.name}: {ok}/{len(finished)} ({pct:.1f}%)")

        if providers and finished:
            all_ok = sum(
                1 for m in finished
                if all(
                    (p.id, m.fk_home_team, m.date) in elo_keys
                    and (p.id, m.fk_away_team, m.date) in elo_keys
                    for p in providers
                )
            )
        all_pct = (100.0 * all_ok / len(finished)) if finished else 0.0

        print(f"\n[{name}] mecze={len(comp_matches)} (zakonczone={len(finished)}), zakres={min_d}..{max_d}")
        print("  " + " | ".join(per_prov_str))
        print(f"  WSZYSCY DOSTAWCY RAZEM: {all_ok}/{len(finished)} ({all_pct:.1f}%)")

    missing_any = False
    for p in providers:
        unmapped = sorted(
            teams[tid].name for tid in active_team_ids
            if tid not in mapped_by_provider[p.id] and tid in teams
        )
        if unmapped:
            if not missing_any:
                print("\n--- Druzyny z meczow bez mapowania w provider_team ---")
                missing_any = True
            print(f"  {p.name} ({len(unmapped)}): {', '.join(unmapped)}")

    if not missing_any:
        print("\nWszystkie druzyny z meczow sa zmapowane u wszystkich dostawcow.")
    print("==========================================================\n")


def print_db_report(session: Session | None = None) -> None:
    if session is not None:
        _build_report(session)
        return
    with db.get_session() as own_session:
        _build_report(own_session)


if __name__ == "__main__":
    print_db_report()
