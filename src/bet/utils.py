"""
Utilities for TikTok Uploader
"""

DARKRED = '\033[31m'
MAGENTA = '\033[35m'
FAIL = '\033[91m'
OKGREEN = '\033[92m'
WARNING = '\033[93m'
OKBLUE = '\033[94m'
OKCYAN = '\033[96m'
ENDC = '\033[0m'
BOLD = '\033[1m'
UNDERLINE = '\033[4m'


def bold(text: str) -> str:
    """Returns the input bolded."""
    return BOLD + text + ENDC


def green(text: str) -> str:
    """Returns the input green."""
    return OKGREEN + text + ENDC


def red(text: str) -> str:
    """Returns the input red."""
    return FAIL + text + ENDC


def dark_red(text: str) -> str:
    """Returns the input dark red."""
    return DARKRED + text + ENDC


def blue(text: str) -> str:
    """Returns the input blue."""
    return OKBLUE + text + ENDC


def cyan(text: str) -> str:
    """Returns the input blue."""
    return OKCYAN + text + ENDC

def yellow(text: str) -> str:
    """Returns the input yellow."""
    return WARNING + text + ENDC


def magenta(text: str) -> str:
    """Returns the input magenta."""
    return MAGENTA + text + ENDC
