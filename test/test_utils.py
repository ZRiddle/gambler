
import pytest

from src import leagues, utils


@pytest.mark.parametrize(
    "name,sport,result",
    [
        # Non-team sports - Don't do anything
        ("The Rockets", leagues.Sport.BASKETBALL, "The Rockets"),
        ("The Rockets", leagues.Sport.BASEBALL, "The Rockets"),
        ("The Rockets", leagues.Sport.HOCKEY, "The Rockets"),
        ("The Rockets", leagues.Sport.SOCCER, "The Rockets"),
        ("The Rockets", leagues.Sport.FOOTBALL, "The Rockets"),

        # Singles
        ("Oleksii Krutykh", leagues.Sport.MMA, "Krutykh"),  # Bovada
        ("Martin Biolek", leagues.Sport.TABLE_TENNIS, "Biolek"),  # BetUS
        ("Auger-Aliassime, Felix", leagues.Sport.BOXING, "Aliassime"),  # BetOnline
        ("Xinyu Wang", leagues.Sport.TENNIS, "Wang"),  # EveryGame
        ("Ugo Carabelli, Camilo", leagues.Sport.TENNIS, "Carabelli"),  # Betonline - 2 names

        # Doubles
        ("Guo H / Jiang X", leagues.Sport.TENNIS, "Guo & Jiang"),  # Bovada
        ("Kyoka Okamura / Ayano Shimizu", leagues.Sport.TENNIS, "Okamura & Shimizu"),  # BetUS
        ("J. Fourlis/K. Swan", leagues.Sport.TENNIS, "Fourlis & Swan"),  # BetUS
        ("Guo & Jiang", leagues.Sport.TENNIS, "Guo & Jiang"),  # BetOnline
        ("Melichar-Martinez & Perez", leagues.Sport.TENNIS, "Martinez & Perez"),  # BetOnline
        ("Kichenok L/Ostapenko J", leagues.Sport.TENNIS, "Kichenok & Ostapenko"),  # EveryGame
        ("Hsieh/Mertens", leagues.Sport.TENNIS, "Hsieh & Mertens"),  # EveryGame

    ]
)
def test_clean_name(name: str, sport: leagues.Sport, result: str):
    assert utils.clean_name(name, sport) == result

