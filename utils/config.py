import typer
import toml

class Config:
    _instance = None

    def __new__(cls, file_path: str = None):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            if file_path:
                cls._instance.config = cls.load_config(file_path)
            else:
                cls._instance.config = {}
        return cls._instance

    @staticmethod
    def load_config(file_path: str) -> dict:
        with open(file_path, 'r') as config_file:
            config = toml.load(config_file)
        return config

    def get_config(self):
        return self.config
    
def inject_config(**defaults):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            config = Config().get_config()
            injected_args = {key: config.get(key, default) for key, default in defaults.items()}
            return func(*args, **{**injected_args, **kwargs})
        return wrapper
    return decorator
