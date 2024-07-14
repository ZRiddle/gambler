# EVFrontRunner

The goal of this project is to create a tool that can automatically place bets on sportsbooks 
based on the expected value of the bet. This is done by using the PinnacleOddsDropper API to get 
alerts on value bets and then placing the bets on the sportsbooks that are supported by this tool.

See [this](https://www.pinnacleoddsdropper.com/guides/why-are-pinnacles-odds-so-sharp) 
article for a more in-depth explanation


## Links

Please use my referral links to sign up for these services and sportsbooks:
- [PinnacleOddsDropper](https://www.pinnacleoddsdropper.com/?via=zach) (Required) - 
This is required for this repo to work.
- VPN (Optional) - I use [SurfShark](https://surfshark.club/friend/UwT5GPxU)
- [SmartProxy](dashboard.smartproxy.com/register?referral_code=87139e0b38563e72b7b4f6b990ea6d6fbc37039e) (Optional)
I use this to scrape lines from sportsbooks from a different location to avoid suspicion. Use the residential proxies.
- Supported SportsBooks
    - [Bovada](https://www.bovada.lv/)
    - [EveryGame](https://link.everygame.eu/c/420004)
    - [BetOnline](https://www.betonline.ag/?RAF=BB5F17DF&product=SPO)
    - [SportsBetting](https://www.sportsbetting.ag/?RAF=FB99BF6B&product=SPO)
    - [BetWhale](https://betwhale.ag/)
- In progress SportsBooks
    - [BetUS](https://www.betus.com.pa/)
    - [BetNow](https://www.betnow.eu/)
    - [NitroBetting](https://play.nitrobetting.eu/)


## Setup

1. Clone this repo locally
2. Ensure you have Python 3.11+ installed
3. Copy and update `config.toml.temp` to `config.toml` file and update configuration values
4. Depending on the SportsBooks you want to use, you will set the `is_active` flag to `true`.  Similarly with the `is_betting_active` flag.
5. Install [poetry](https://python-poetry.org/docs/#installation).  Follow the instructions and use `pipx` to install `poetry`.  A global install is fine.
6. Run `poetry install` to install required dependencies. `poetry` will create a virtual environment automatically.  You can see your virtual environment by running `poetry env info` to get the path.  You can activate your virtual environment with `poetry shell` and deactivate with `exit`.
7. To find the binary for `gm` run `poetry run which gm` and add this to your $PATH variable. 
8. To see your config for poetry, run `poetry config --list`
9. In your virtual envinroment, run `gm db init` to set up the DB.  Copy the `data/payments.template.json` and rename as `data/payments.json` if it throws an error.
10.  Follow the setup guides (below) for POD and any sportsbooks you are using.
11. Run `gm scrape --async` to scrape events from the active sportsbooks

## POD Setup

#### Export your user id
After signing up and logging into the [terminal](https://www.pinnacleoddsdropper.com/terminal),
open the browser dev tools and you can find your user id. It will start with `user_`.
![img](img/pod-setup-1.png)

Export this as the env variable `POD_USER_ID`.

#### Getting session

You will need to save 4 other variables to the `.pod_auth_token` file.

You will need to find a `tokens` api call in the network tab of dev tools.
It's easier to find if you sort the calls (step 3 below).
![](img/pod-setup-2.png)

The `sess_id` can be found in the url for the call.  
There are 2 other variables, `__client_uat` and `__client`, that can 
be found in the request cookies for this api call.
`__session` will be set later on by the service.

#### Setting up POD Alerts

For every sport, create a "Dropping Odds" alert with a similar setup as below.
Make sure the "Nickname" has the sport name.

![img](img/pod-alerts-setup.png)


## BetOnline / SportsBetting Auth Setup

With dev tools open, click on your profile and go to "Bet History".
Then go to the network tab and find a `token` api call.
Go to the `Response` tab. Copy everything and paste it into `.betonline_auth_token`
![img](img/betonline-setup.png)

## EveryGame Auth setup

For everygame, all we need is the `.ASPXFORMSAUTH` cookie value.
Follow the steps below to find it.

After copying that. Simply run `gm eg XXXX` where XXXX is the token and it will save the 
cookie value to `.everygame_auth_token`.

![img](img/evergame-setup.png)

## Bovada Auth setup

## BetWhale Auth setup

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

