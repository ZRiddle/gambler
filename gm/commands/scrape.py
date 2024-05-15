import typer
from tools.pod import maps
from tools import async_fcns

app = typer.Typer()

@app.command()
def scrape(site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
            all_sports: bool = typer.Option(False, "--all-sports", "-a", help="Scrape all sports.", is_flag=True),
            async_: bool = typer.Option(False, "--async", "-c", help="Run scrape asynchronously.", is_flag=True)):
    """scrape _summary_

    Args:
        site (str, optional): _description_. Defaults to typer.Option(None, "--site", "-s", help="The site to scrape.").
        all_sports (bool, optional): _description_. Defaults to typer.Option(False, "--all-sports", "-a", help="Scrape all sports.", is_flag=True).
        async_ (bool, optional): _description_. Defaults to typer.Option(False, "--async", "-c", help="Run scrape asynchronously.", is_flag=True).
    """
    if site:
        scrape_fcn = maps.SITE_SCRAPE_FCN[site.strip().lower()]
        scrape_fcn(all_sports=all_sports)
        return
    for site, fcn in maps.SITE_SCRAPE_FCN.items():
        if async_:
            async_fcns.scrape(site, all_sports)
        else:
            fcn(all_sports=all_sports)
