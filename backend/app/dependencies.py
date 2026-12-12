from backend.app.config import get_settings
from backend.app.persistence import Database

database = Database(get_settings().database)
