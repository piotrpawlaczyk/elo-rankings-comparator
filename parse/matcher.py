from difflib import SequenceMatcher

from sqlalchemy.orm import Session

from db.schemes import Team
from parse import db
from parse.ratings_common import TeamRatingsData
from parse.utils import slugify


def match_country(session: Session, provider_id: int,
                  external_id: str, external_name: str) -> int | None:
    existing = db.get_provider_country(session, external_id, provider_id)
    if existing is not None:
        return existing.fk_country_id

    country_id = db.find_country_id_by_external_id(session, external_id)
    if country_id is None:
        return None

    db.get_or_create_provider_country(session, external_id, provider_id, country_id, external_name)
    return country_id


def _name_similarity(ext_name: str, db_name: str) -> float:
    a = slugify(ext_name).replace("-", " ")
    b = slugify(db_name).replace("-", " ")
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    score = SequenceMatcher(None, a, b).ratio()
    a_tokens = a.split()
    b_tokens = b.split()

    if all(any(bt.startswith(at) for bt in b_tokens) for at in a_tokens):
        score = max(score, 0.85)
    elif all(any(at.startswith(bt) for at in a_tokens) for bt in b_tokens):
        score = max(score, 0.85)

    return score


def _top_candidates(ext_name: str, free_teams: list[Team],
                    limit: int = 2, min_score: float = 0.35) -> list[tuple[Team, float]]:
    scored = [(team, _name_similarity(ext_name, team.name)) for team in free_teams]
    scored = [(team, s) for team, s in scored if s >= min_score]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]


def _ask_yes_no(prompt: str) -> bool:
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("t", "tak", "y", "yes"):
            return True
        if answer in ("n", "nie", "no", ""):
            return False
        print("Wpisz 't' (tak) lub 'n' (nie).")


def match_teams(session: Session, provider_id: int, external_items: list[tuple[str, str]],
                candidate_teams: list[Team], fk_country: int | None = None,
                interactive: bool = True, max_attempts: int = 2,
                provider_name: str = "nowy") -> dict[str, int | None]:
    result: dict[str, int | None] = {}
    used_team_ids = db.get_mapped_team_ids(session, provider_id)
    candidates_by_id = {team.id: team for team in candidate_teams}
    unmatched: list[tuple[str, str]] = []

    # 1. Już zapisane w provider_team dla tego providera
    pending: list[tuple[str, str]] = []
    for ext_id, ext_name in external_items:
        existing = db.get_provider_team(session, ext_id, provider_id)
        if existing is not None:
            result[ext_id] = existing.fk_team_id
            used_team_ids.add(existing.fk_team_id)
        else:
            pending.append((ext_id, ext_name))

    # 2. Automatyczne dopasowanie (ten sam external_id u innego providera albo identyczna nazwa)
    needs_fuzzy: list[tuple[str, str]] = []
    for ext_id, ext_name in pending:
        matched_id = db.find_team_id_by_external_id(session, ext_id, fk_country=fk_country)
        if matched_id is not None and matched_id not in used_team_ids:
            db.get_or_create_provider_team(session, ext_id, provider_id, matched_id, ext_name)
            result[ext_id] = matched_id
            used_team_ids.add(matched_id)
            continue

        exact_matches = [
            team for team in candidate_teams
            if team.id not in used_team_ids and team.name.lower() == ext_name.lower()
        ]
        if len(exact_matches) == 1:
            matched_id = exact_matches[0].id
            db.get_or_create_provider_team(session, ext_id, provider_id, matched_id, ext_name)
            result[ext_id] = matched_id
            used_team_ids.add(matched_id)
            continue

        needs_fuzzy.append((ext_id, ext_name))

    # 3. Fuzzy matching z max 2 probami potwierdzenia w konsoli
    if needs_fuzzy and interactive:
        print(f"\n=== Dopasowywanie klubow: NOWY ({provider_name}) -> ISTNIEJACY (baza) ===")

    for ext_id, ext_name in needs_fuzzy:
        if not interactive:
            unmatched.append((ext_id, ext_name))
            result[ext_id] = None
            continue

        free_teams = [t for t in candidate_teams if t.id not in used_team_ids]
        proposals = _top_candidates(ext_name, free_teams, limit=max_attempts)
        matched_id = None

        for attempt, (team, score) in enumerate(proposals, start=1):
            prompt = (
                f"[{attempt}/{len(proposals)}] NOWY ({provider_name}): '{ext_name}' ({ext_id}) "
                f"-> BAZA: '{team.name}' (id={team.id}, podobienstwo={score:.2f}). Pasuje? [t/n]: "
            )
            if _ask_yes_no(prompt):
                matched_id = team.id
                break

        if matched_id is not None:
            db.get_or_create_provider_team(session, ext_id, provider_id, matched_id, ext_name)
            result[ext_id] = matched_id
            used_team_ids.add(matched_id)
        else:
            unmatched.append((ext_id, ext_name))
            result[ext_id] = None

    # 4. Reczne przypisanie po id z bazy (lub Enter = skip/None)
    if unmatched and interactive:
        remaining_db_teams = [t for t in candidate_teams if t.id not in used_team_ids]
        print("\n=== Pozostale niedopasowane druzyny w BAZIE ===")
        for team in remaining_db_teams:
            print(f"  id={team.id:<4} | {team.name}")
        print(f"=== Reczne mapowanie: NOWY ({provider_name}) -> podaj team.id z BAZY (Enter = pomin) ===")

        for ext_id, ext_name in unmatched:
            while True:
                raw = input(f"  NOWY ({provider_name}): '{ext_name}' ({ext_id}) -> BAZA team.id (lub Enter): ").strip()
                if raw == "":
                    result[ext_id] = None
                    break
                if not raw.isdigit():
                    print("    Podaj liczbe (team.id) albo nacisnij Enter, zeby pominac.")
                    continue
                chosen_id = int(raw)
                if chosen_id not in candidates_by_id:
                    print(f"    Brak druzyny o id={chosen_id} na liscie kandydatow.")
                    continue
                if chosen_id in used_team_ids:
                    print(f"    Druzyna id={chosen_id} jest juz przypisana u tego providera.")
                    continue
                db.get_or_create_provider_team(session, ext_id, provider_id, chosen_id, ext_name)
                result[ext_id] = chosen_id
                used_team_ids.add(chosen_id)
                break

    return result


def _rank_key(item: TeamRatingsData) -> float:
    return item.rank if item.rank is not None else float("inf")


def match_db_teams_to_external(session: Session, provider_id: int, db_teams: list[Team],
                               external_items: list[TeamRatingsData],
                               interactive: bool = True, max_attempts: int = 2,
                               provider_name: str = "nowy") -> dict[int, str | None]:
    result: dict[int, str | None] = {}
    items_by_id = {item.external_id: item for item in external_items}
    used_ext_ids: set[str] = set()
    pending_teams: list[Team] = []

    # 1. Już zapisane w provider_team dla tego providera
    for team in db_teams:
        existing = db.get_provider_team_by_team_id(session, team.id, provider_id)
        if existing is not None:
            result[team.id] = existing.external_id
            used_ext_ids.add(existing.external_id)
        else:
            pending_teams.append(team)

    # 2. Automatyczne dopasowanie: dokladnie 1 nieprzypisany kandydat o identycznej nazwie
    needs_prompt: list[Team] = []
    for team in pending_teams:
        exact = [
            item for item in external_items
            if item.external_id not in used_ext_ids
            and item.external_name.lower() == team.name.lower()
        ]
        if len(exact) == 1:
            chosen = exact[0]
            db.get_or_create_provider_team(
                session, chosen.external_id, provider_id, team.id, chosen.external_name,
            )
            result[team.id] = chosen.external_id
            used_ext_ids.add(chosen.external_id)
        else:
            needs_prompt.append(team)

    # 3. Niejednoznaczne (np. 3x Arsenal) lub fuzzy — maks. 2 proby w konsoli
    unmatched: list[Team] = []
    if needs_prompt and interactive:
        print(f"\n=== Dopasowywanie klubow: ISTNIEJACY (baza) -> NOWY ({provider_name}) ===")

    for team in needs_prompt:
        if not interactive:
            unmatched.append(team)
            result[team.id] = None
            continue

        free_items = [item for item in external_items if item.external_id not in used_ext_ids]
        scored = [
            (item, _name_similarity(team.name, item.external_name))
            for item in free_items
        ]
        scored = [(item, s) for item, s in scored if s >= 0.45]
        # Sortujemy po podobienstwie malejaco, a przy remisie (np. 3x Arsenal) po najlepszym rankingu
        scored.sort(key=lambda pair: (-round(pair[1], 3), _rank_key(pair[0])))
        proposals = scored[:max_attempts]

        chosen_item: TeamRatingsData | None = None
        for attempt, (item, score) in enumerate(proposals, start=1):
            meta_str = f", {item.meta}" if item.meta else ""
            prompt = (
                f"[{attempt}/{len(proposals)}] BAZA: '{team.name}' (id={team.id}) "
                f"-> NOWY ({provider_name}): '{item.external_name}' (id={item.external_id}{meta_str}, "
                f"podobienstwo={score:.2f}). Pasuje? [t/n]: "
            )
            if _ask_yes_no(prompt):
                chosen_item = item
                break

        if chosen_item is not None:
            db.get_or_create_provider_team(
                session, chosen_item.external_id, provider_id, team.id, chosen_item.external_name,
            )
            result[team.id] = chosen_item.external_id
            used_ext_ids.add(chosen_item.external_id)
        else:
            unmatched.append(team)
            result[team.id] = None

    # 4. Reczne podanie external_id dla niedopasowanych druzyn z bazy (Enter = pomin)
    if unmatched and interactive:
        print(f"\n=== Reczne mapowanie: BAZA -> podaj external_id ({provider_name}) lub Enter = pomin ===")
        for team in unmatched:
            while True:
                raw = input(
                    f"  BAZA: '{team.name}' (id={team.id}) -> {provider_name} external_id (lub Enter): "
                ).strip()
                if raw == "":
                    result[team.id] = None
                    break
                if raw not in items_by_id:
                    print(f"    Brak rekordu o id={raw!r} w danych {provider_name}.")
                    continue
                if raw in used_ext_ids:
                    print(f"    Rekord id={raw!r} jest juz przypisany do innej druzyny.")
                    continue
                chosen = items_by_id[raw]
                db.get_or_create_provider_team(
                    session, chosen.external_id, provider_id, team.id, chosen.external_name,
                )
                result[team.id] = chosen.external_id
                used_ext_ids.add(chosen.external_id)
                break

    return result
