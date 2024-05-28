from pathlib import Path

def get_project_root() -> Path:
    """Returns project root folder."""
    return Path(__file__).parent.parent

def get_data_dir() -> Path:
    """Returns data folder."""
    return get_project_root() / "data"
