from parse.parser import (
    ALL_LEAGUES,
    BUNDESLIGA,
    EKSTRAKLASA,
    LA_LIGA,
    LIGUE_1,
    PREMIER_LEAGUE,
    SERIE_A,
    TOP_5,
    parse,
)

if __name__ == "__main__":
    parse(PREMIER_LEAGUE, season="2025-2026")
