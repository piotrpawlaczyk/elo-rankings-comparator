from dataclasses import dataclass
from datetime import date as Date

from parse.beyondELO import parse as beyond_parse
from parse.clubELO import parse as clubelo_parse
from parse.opta import parse as opta_parse
from parse.utils import season_to_dates, to_date
from parse.verify import print_db_report


@dataclass(frozen=True)
class League:
    name: str
    code: str
    country_code: str

    @property
    def id(self) -> str:
        return self.code


PREMIER_LEAGUE = League("Premier League", "eng.1", "ENG")
LA_LIGA = League("La Liga", "esp.1", "ESP")
BUNDESLIGA = League("Bundesliga", "ger.1", "GER")
SERIE_A = League("Serie A", "ita.1", "ITA")
LIGUE_1 = League("Ligue 1", "fra.1", "FRA")
EKSTRAKLASA = League("Ekstraklasa", "pol.1", "POL")

TOP_5 = [PREMIER_LEAGUE, LA_LIGA, BUNDESLIGA, SERIE_A, LIGUE_1]
ALL_LEAGUES = [*TOP_5, EKSTRAKLASA]


def _resolve_date_range(season: str | None, date_from: Date | str | None,
                        date_to: Date | str | None) -> tuple[Date, Date]:
    if season is None and date_from is None and date_to is None:
        raise ValueError("Podaj 'season' (np. '2024-2025') albo 'date_from' i 'date_to'")
    if season is not None and (date_from is not None or date_to is not None):
        raise ValueError("Podaj albo 'season', albo 'date_from'/'date_to' — nie oba naraz")
    if season is not None:
        return season_to_dates(season)
    if date_from is None or date_to is None:
        raise ValueError("Podaj obie daty: 'date_from' i 'date_to'")

    start, end = to_date(date_from), to_date(date_to)
    if start > end:
        raise ValueError("date_from nie moze byc pozniejsze niz date_to")
    return start, end


def parse(leagues: League | list[League], season: str | None = None,
          date_from: Date | str | None = None, date_to: Date | str | None = None,
          report: bool = True) -> None:
    start, end = _resolve_date_range(season, date_from, date_to)
    league_list = [leagues] if isinstance(leagues, League) else list(leagues)
    if not league_list:
        raise ValueError("Lista lig nie moze byc pusta")

    league_ids = [lg.id for lg in league_list]
    country_codes = list(dict.fromkeys(lg.country_code for lg in league_list))

    beyond_parse.parse(league_ids, start, end)
    clubelo_parse.parse(country_codes, start, end, level=1)
    opta_parse.parse(league_ids, start, end)

    if report:
        print_db_report()
