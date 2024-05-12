import toml
import typer

app = typer.Typer()

def load_config(file_path: str = "config.toml"):
    with open(file_path, "r") as file:
        return toml.load(file)

config = load_config()

@app.command()
def show_config():
    """
    Display the entire configuration.
    """
    typer.echo(config)

@app.command()
def show_section(section: str):
    """
    Display a specific section of the configuration.
    """
    if section in config:
        typer.echo(config[section])
    else:
        typer.echo("Section not found in configuration.")

@app.command()
def show_detail(section: str, key: str):
    """
    Display details for a specific key in a section of the configuration.
    """
    if section in config:
        if key in config[section]:
            typer.echo(config[section][key])
        else:
            typer.echo(f"Key '{key}' not found in section '{section}'.")
    else:
        typer.echo(f"Section '{section}' not found in configuration.")

if __name__ == "__main__":
    app()
