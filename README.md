# EVFrontRunner

The goal of this project is to create a tool that can automatically place bets on sportsbooks 
based on the expected value of the bet. This is done by using the PinnacleOddsDropper API to get 
alerts on value bets and then placing the bets on the sportsbooks that are supported by this tool.

## Setup

1. Copy this repo locally
2. Run `make setup` to install the required packages
3. Run `gm db init` to setup the DB
4. Open `src/global_config.py` to turn on/off the sportsbooks you want to use
5. Run `gm scrape -a --async` to scrape events from the active sportsbooks


## Links

Please use my referral links to sign up for these services and sportsbooks:
- [PinnacleOddsDropper](https://www.pinnacleoddsdropper.com/?via=zach) (Required) - 
This is required for this repo to work.
- VPN (Optional) - I use [SurfShark](https://surfshark.club/friend/UwT5GPxU)
- [SmartProxy](dashboard.smartproxy.com/register?referral_code=87139e0b38563e72b7b4f6b990ea6d6fbc37039e) (Optional)
I use this to scrape lines from sportsbooks from a different location to avoid suspicion. Use the residential proxies.
- Supported SportsBooks
    - [Bovada](https://www.bovada.lv/welcome/P4DSZZN/join?extcmpid=rafcopy)
    - [EveryGame](https://link.everygame.eu/c/420004)
    - [BetOnline](https://www.betonline.ag/?RAF=BB5F17DF&product=SPO)
    - [SportsBetting](https://www.sportsbetting.ag/?RAF=FB99BF6B&product=SPO)
    - [BetWhale](https://betwhale.ag/)
- In progress SportsBooks
    - [BetUS](https://www.betus.com.pa/)
    - [BetNow](https://www.betnow.eu/)
    - [NitroBetting](https://play.nitrobetting.eu/)

## Cli Commands

- `gm run` - Run the main loop to place get alerts and place bets
- `gm stats` - Display dashboard of open and previous bets as well as PnL
- `gm scrape` - Scrape events from the sportsbooks
  - `-a` - Scrape all sports (default is to only scrape 9 sports that get alerts)
  - `--async` - Scrape events asynchronously, launches a new thread for each sportsbook
  - `-s` - Scrape specific sports
- `gm db init` - Initialize the database
- `gm arb` - Search for arbitrage opportunities across sportsbooks (usually not very many)
  - `-m` - match an event name or sport name. i.e. `-m basketball` or `-m lakers`
  - `-b` - turn on betting for arbitrage opportunities


# TODO
- [X] SportsBetting/BetOnline FreePlay - Set this up to automatically use FreePlay balance when available.
- [X] Support multiple account logins for each sportsbook
- [X] Setup async bets
- [ ] Create model to evaluate how good an alert is when it comes in and then use model to decide how much to bet.
- [ ] Setup a simulator to run strategies on historical bets.
- [ ] Setup live alerts and scraping
- [ ] BetUS betting - There's no coherent api so this will require
setting up a selenium bot to place bets which is a bit more complicated

