
import pytest

from tools import leagues, utils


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
        ("Vallejo A D / Jiang X", leagues.Sport.TENNIS, "Jiang & Vallejo"),  # Bovada
        ("Kyoka Okamura / Ayano Shimizu", leagues.Sport.TENNIS, "Okamura & Shimizu"),  # BetUS
        ("J. Fourlis/K. Swan", leagues.Sport.TENNIS, "Fourlis & Swan"),  # BetUS
        ("Guo & Jiang", leagues.Sport.TENNIS, "Guo & Jiang"),  # BetOnline
        ("Melichar-Martinez & Perez", leagues.Sport.TENNIS, "Martinez & Perez"),  # BetOnline
        ("Kichenok L/Ostapenko J", leagues.Sport.TENNIS, "Kichenok & Ostapenko"),  # EveryGame
        ("Hsieh/Mertens", leagues.Sport.TENNIS, "Hsieh & Mertens"),  # EveryGame

        ("Home Goals (5 Games)", leagues.Sport.HOCKEY, "Home Goals"),
        ("Away Runs (10 Games)", leagues.Sport.BASEBALL, "Away Runs"),

        ("Under", leagues.Sport.TENNIS, "Under"),
        ("Over", leagues.Sport.TENNIS, "Over"),
        ("NC STATE (#13)", leagues.Sport.FOOTBALL, "North Carolina St"),
        ("South Dakota State", leagues.Sport.FOOTBALL, "South Dakota St"),
        ("South Dakota St", leagues.Sport.FOOTBALL, "South Dakota St"),
        ("Saint Mary's", leagues.Sport.FOOTBALL, "St Marys"),
    ]
)
def test_clean_name(name: str, sport: leagues.Sport, result: str):
    assert utils.clean_name(name, sport) == result


@pytest.mark.parametrize(
    "phrase,word,replacement,result",
    [
        ("The Rockets", "The", "", "Rockets"),
        ("Basketball Jones", "Basketball", "", "Jones"),
        ("Warszawa Slayers", "warszawa", "Warsaw", "Warsaw Slayers"),
    ]
)
def test_remove_word(phrase: str, word: str, replacement: str, result: str):
    assert utils.replace_word(phrase, word, replacement) == result
