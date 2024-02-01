import click


@click.group("main")
def main():
    """Cli entry-point"""


@main.command()
@click.option("-s", "--site")
def bet(site: str):
    print(site)


if __name__ == "__main__":
    main()
