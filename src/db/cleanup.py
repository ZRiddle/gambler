import dataclasses as dc
from src.db import *
from src.utils.special_team_map import SPECIAL_TEAM_MAP
from src.utils import SPORTS_WITHOUT_TEAM_NAMES



# Words that are ignored when comparing team names
_DUMB_MATCHES = [
    "&",
    "Advance",
    "Al",
    "Am",
    "Asv",
    "Athletic",
    "Atletico",
    "Basket",
    "Bay",
    "Beitar",
    "Belediyespor",
    "Cal",
    "Central",
    "Citizen",
    "City",
    "Club",
    "College",
    "Coast",
    "County",
    "De",
    "Del",
    "Deportivo",
    "Den",
    "East",
    "Eastern",
    "El",
    "En",
    "Fortuna",
    "Futbol",
    "George",
    "Gimnasia",
    "Hapoel",
    "Independiente",
    "Inter",
    "Irony",
    "Jong",
    "La",
    "Las",
    "Le",
    "Los",
    "Maccabi",
    "Mes",
    "Municipal",
    "Nad",
    "New",
    "North",
    "Northern",
    "Of",
    "Olympic",
    "Pro",
    "Real",
    "Rio",
    "Saint",
    "San",
    "Sao",
    "Sk",
    "Slovan",
    "South",
    "Southern",
    "Sport",
    "Sporting",
    "State",
    "St",
    "Tech",
    "Town",
    "Tre",
    "West",
    "Western",
    "Wsg",
    "United",
    "Uniao",
    "Union",
    "Unirea",
    "University",
    "Virtus",
    "Volley",
    "Wein",
    "Wien",
    "Weis",
]

_sports_without_team_names = [sport.capitalize() for sport in SPORTS_WITHOUT_TEAM_NAMES]


@dc.dataclass
class PossibleMatch:
    """Possible match between two teams."""
    match_str: str
    event_str: str
    ev_str: str

    def log(self):
        """Log the match."""
        logger.info(green(self.match_str))
        logger.info(self.event_str)
        logger.info(self.ev_str)





# Clean up similar team names in the database
# Example: "Linkopings" vs "Linkoping"
# Use event name and game time to match similar teams
def find_similar_teams(sport_id: int):
    special_team_keys_lower = {k.lower(): True for k in SPECIAL_TEAM_MAP.keys()}
    with get_session() as session:
        events_matched = []
        matches = []
        # Get by sport
        events = (
            session.query(Event)
            .filter(Event.sport_id == sport_id)
            # ignore events with no name or empty name
            .filter(Event.name != None)
            .filter(Event.start_date > dt.datetime.utcnow() - dt.timedelta(days=0))
            .order_by(Event.start_date)
            .all()
        )
        sport_name = ALL_SPORTS[sport_id-1]
        logger.info(f"{sport_name}:\t{len(events)} events found.")
        # search for similar team names for events with the same exact start_date
        # Similar team name is defined as having any matching word in the home or away team
        # Ex: 'Nurnberg Ice Tigers' would match with 'Nuremberg Ice Tigers' because of 'Ice Tigers'
        for event in events:
            if event in events_matched:
                continue
            event_home = event.name.split(" vs ")[0]
            event_away = event.name.split(" vs ")[1]
            if event_home == event_away:
                continue
            for ev in events:
                # Since it's ordered by start date, break as soon as we go beyond the current event
                if ev.start_date > event.start_date:
                    break
                if ev.name == event.name:
                    # Skip same event
                    continue
                if ev.start_date == event.start_date:
                    ev_home = ev.name.split(" vs ")[0]
                    ev_away = ev.name.split(" vs ")[1]
                    if ev_home == ev_away:
                        continue
                    for event_team, ev_team in [
                        (event_home, ev_home),
                        (event_home, ev_away),
                        (event_away, ev_home),
                        (event_away, ev_away),
                    ]:
                        word_match = sum(
                            word in event_team.split() for word in ev_team.split() if word not in _DUMB_MATCHES
                        )
                        doubles_match = (
                            ("&" in event_team) == ("&" in ev_team) if sport_name in _sports_without_team_names else True
                        )
                        if doubles_match and word_match > 0 and event_team != ev_team:
                            if event_team.lower() in special_team_keys_lower:
                                continue
                            if ev_team.lower() in special_team_keys_lower:
                                continue
                            longer_name = event_team if len(event_team) >= len(ev_team) else ev_team
                            shorter_name = event_team if len(event_team) < len(ev_team) else ev_team
                            # logger.info(f'Similar team names found:    "{longer_name}": "{shorter_name}",')
                            # Log event names and links
                            events_links = ev_links = ""
                            if event.bovada_link:
                                events_links += f" {event.bovada_link}"
                            if event.betonline_link:
                                events_links += f" | {event.betonline_link}"
                            if event.everygame_link:
                                events_links += f" | {event.everygame_link}"
                            if event.betwhale_link:
                                events_links += f" | {event.betwhale_link}"
                            if ev.bovada_link:
                                ev_links += f" {ev.bovada_link}"
                            if ev.betonline_link:
                                ev_links += f" | {ev.betonline_link}"
                            if ev.everygame_link:
                                ev_links += f" | {ev.everygame_link}"
                            if ev.betwhale_link:
                                ev_links += f" | {ev.betwhale_link}"
                            # logger.info(f" - {event.name}  {events_links}")
                            # logger.info(f" - {ev.name}  {ev_links}")
                            matches.append(PossibleMatch(
                                f'    "{longer_name}": "{shorter_name}",',
                                f" - {event.name}  {events_links}",
                                f" - {ev.name}  {ev_links}",
                            ))
                            if ev not in events_matched:
                                events_matched.append(ev)
                            if event not in events_matched:
                                events_matched.append(event)
        # Sort matches by match_str
        matches.sort(key=lambda x: x.match_str)
        for match in matches:
            match.log()
        with open("similar_teams.txt", "w") as f:
            for match in matches:
                f.write(f"{match.match_str}\n")

if __name__ == "__main__":
    import sys
    sport_id = int(sys.argv[1])
    find_similar_teams(sport_id)
    logger.info("Done.")
