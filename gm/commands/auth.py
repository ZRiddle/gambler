import typer

from tools.pod import maps

app = typer.Typer()

@app.command()
def auth(site: str = typer.Option(None, "--site", "-s", help="The site to sync.")):
    """Authenticate the site."""
    if site:
        auth_fcn = maps.SITE_AUTH_FCN[site.strip().lower()]
        auth_fcn(force=True)
        return
    for site, auth_fcn in maps.SITE_AUTH_FCN.items():
        auth_fcn()
