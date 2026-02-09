#!/usr/bin/env python3
"""
CLI commands for authentication management.
"""

import click
from src.auth_manager import AuthManager
from src.utils.gm_logging import get_logger

logger = get_logger(__name__)


@click.group()
def auth():
    """Manage authentication tokens for sportsbooks."""
    pass


@auth.command()
@click.argument('book', type=click.Choice(['bovada', 'betonline', 'betwhale', 'everygame', 'sbetting', 'betus', 'betnow', 'nitro']))
def fetch(book):
    """Interactively fetch auth token for a specific book."""
    manager = AuthManager()
    
    click.echo(f"Starting interactive login for {book.title()}...")
    click.echo("A browser window will open. Please login and the token will be captured automatically.")
    click.echo("Note: You may need to disable 2FA temporarily for some books.")
    
    token = manager.fetch_token_interactive(book)
    
    if token:
        manager.save_token(book, token)
        click.echo(click.style(f"✓ Successfully fetched and saved token for {book.title()}", fg='green'))
    else:
        click.echo(click.style(f"✗ Failed to fetch token for {book.title()}", fg='red'))


@auth.command()
@click.option('--book', help='Specific book to validate (omit to check all)')
def validate(book):
    """Validate existing auth tokens."""
    manager = AuthManager()
    
    if book:
        valid = manager.validate_token(book)
        if valid:
            click.echo(click.style(f"✓ {book.title()}: valid", fg='green'))
        else:
            click.echo(click.style(f"✗ {book.title()}: invalid or missing", fg='red'))
    else:
        # Validate all
        books = ['bovada', 'betonline', 'betwhale', 'everygame', 'sbetting', 'betus', 'betnow', 'nitro']
        
        click.echo("Validating auth tokens for all books:")
        click.echo("-" * 40)
        
        for book_name in books:
            valid = manager.validate_token(book_name)
            if valid:
                click.echo(click.style(f"✓ {book_name.title():12} valid", fg='green'))
            else:
                click.echo(click.style(f"✗ {book_name.title():12} invalid or missing", fg='red'))


@auth.command(name='refresh-all')
def refresh_all():
    """Interactively refresh tokens for all active books."""
    manager = AuthManager()
    
    click.echo("Checking auth tokens for all active books...")
    click.echo("You will be prompted to login for any missing or expired tokens.")
    click.echo("-" * 60)
    
    manager.refresh_all_tokens()
    
    click.echo("-" * 60)
    click.echo("Token refresh complete!")


@auth.command()
def status():
    """Show current auth token status."""
    from src.global_config import config
    manager = AuthManager()
    
    click.echo("Authentication Token Status")
    click.echo("=" * 60)
    
    books = ['bovada', 'betonline', 'betwhale', 'everygame', 'sbetting', 'betus', 'betnow', 'nitro']
    
    for book_name in books:
        book_config = config.get(f"books.{book_name}")
        if not book_config:
            continue
            
        is_active = book_config.get("is_active", False)
        is_betting = book_config.get("is_betting_active", False)
        has_token = manager.validate_token(book_name)
        
        status_parts = []
        
        # Active status
        if is_active:
            status_parts.append(click.style("ACTIVE", fg='green'))
        else:
            status_parts.append(click.style("INACTIVE", fg='yellow'))
            
        # Betting status
        if is_betting:
            status_parts.append(click.style("BETTING", fg='green'))
        else:
            status_parts.append(click.style("NO-BET", fg='yellow'))
            
        # Token status
        if has_token:
            status_parts.append(click.style("TOKEN✓", fg='green'))
        else:
            status_parts.append(click.style("TOKEN✗", fg='red'))
            
        status_str = " | ".join(status_parts)
        click.echo(f"{book_name.title():12} {status_str}")
    
    click.echo("=" * 60)
    click.echo("\nUse 'gm auth fetch <book>' to update tokens")
    click.echo("Use 'gm auth refresh-all' to update all active books")


if __name__ == '__main__':
    auth()