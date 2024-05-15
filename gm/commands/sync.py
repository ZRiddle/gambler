import typer
from tools import async_fcns
from tools.pod import maps

app = typer.Typer()

@app.command()
def sync(site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
            number: int = typer.Option(3, "--number", "-n", help="Number of pages to search through.")):
    """Sync transactions from a site."""
    if site:
        sync_fcn = maps.SITE_SYNC_FCN[site.strip().lower()]
        return sync_fcn(n_pages=number)
    for site, sync_fcn in maps.SITE_SYNC_FCN.items():
        sync_fcn(n_pages=number)
