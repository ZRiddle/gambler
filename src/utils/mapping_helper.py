from src.bet.utils import red, yellow
from src.utils import SPECIAL_TEAM_MAP, LEAGUE_NAME_MAP

_SPECIAL_TEAM_MAP_FILEPATH = 'src/utils/mappings/special_team_map.py'
_LEAGUE_MAP_FILEPATH = 'src/utils/mappings/league_map.py'


def write_special_team_map(updated_mapping: dict):
    """Write the map to the special team map file.

    There is a blank line between each new letter start.
    """
    with open(_SPECIAL_TEAM_MAP_FILEPATH, 'w') as f:
        f.write('SPECIAL_TEAM_MAP = {\n')
        # Sort the keys so the file is consistent
        start_letter = "a"
        for key in sorted(updated_mapping.keys(), key=lambda i: i.lower()):
            if key[0].lower() != start_letter:
                f.write('\n')
                start_letter = key[0].lower()
            f.write(f'    "{key}": "{updated_mapping[key]}",\n')
        f.write('}\n')


def write_league_map(updated_mapping: dict):
    """Write the map to the league team map file.

    There is a blank line between each new letter start.
    """
    with open(_LEAGUE_MAP_FILEPATH, 'w') as f:
        f.write('LEAGUE_NAME_MAP = {\n')
        # Sort the keys so the file is consistent
        start_letter = "1"
        for key in sorted(updated_mapping.keys(), key=lambda i: i.lower()):
            if key[0].lower() != start_letter:
                f.write('\n')
                start_letter = key[0].lower()
            f.write(f'    "{key}": "{updated_mapping[key]}",\n')
        f.write('}\n')


def add_special_team_mapping(team_name: str, special_name: str):
    """Add a special team mapping to the special team map."""
    # Verify that the team name is not already in the map and that it is not a special name.
    if team_name in SPECIAL_TEAM_MAP:
        print(red(f"Error: Team name '{team_name}' -> '{SPECIAL_TEAM_MAP[team_name]}' is already in the map."))
        return
    if team_name in SPECIAL_TEAM_MAP.values():
        print(red(f"Error: Team name '{team_name}' is already a special name. No circular mappings!"))
        return
    SPECIAL_TEAM_MAP[team_name] = special_name
    write_special_team_map(SPECIAL_TEAM_MAP)
    print(f"Added mapping: '{team_name}' -> '{special_name}'")


def add_league_mapping(league_name: str, map_name: str):
    """Add a league mapping."""
    if league_name in LEAGUE_NAME_MAP:
        print(yellow(f"Error: League name '{league_name}' -> '{LEAGUE_NAME_MAP[league_name]}' is already in the map."))
        return
    if league_name in LEAGUE_NAME_MAP.values():
        print(red(f"Error: League name '{league_name}' is already a mapped name. No circular mappings!"))
        return
    LEAGUE_NAME_MAP[league_name] = map_name
    write_league_map(LEAGUE_NAME_MAP)
    print(f"Added mapping: '{league_name}' -> '{map_name}'")
