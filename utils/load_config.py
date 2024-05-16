import toml

# Load the configuration file
def load_config():
    """Load and return the configuration from a TOML file."""
    with open('config.toml', 'r') as f:
        config = toml.load(f)

    return config

config = load_config()

# Optionally, you can expose specific parts of the config to simplify access elsewhere.
accounts = config.get("account_config", {})
bets = config.get("bet_config", {})
books = config.get("books", {})
debug = config.get("debug", {})
pod = config.get("pod_config", {})
scrape = config.get("scrape_config", {})
sports = config.get("sports", {})
