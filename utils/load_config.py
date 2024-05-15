import tomllib
from .path import get_project_root

# Load the configuration file
def load_config():
    config = get_project_root() / "config.toml"
    x = str(config.resolve())
    print(x, type(x))
    

    """Load and return the configuration from a TOML file."""
    # with open(f'{CONFIG_PATH}/config.toml', 'r') as f:
    #     config = tomllib.load(f)
    return tomllib.load(x)

# Load the configuration and store it in a global variable.
config = load_config()
config.open('r')

# Optionally, you can expose specific parts of the config to simplify access elsewhere.
accounts = config.get("account_config", {})
bets = config.get("bet_config", {})
books = config.get("books", {})
debug = config.get("debug", {})
pod = config.get("pod_config", {})
scrape = config.get("scrape_config", {})
sports = config.get("sports", {})
