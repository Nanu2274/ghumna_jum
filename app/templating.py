from fastapi.templating import Jinja2Templates

from app.config import BASE_DIR

# One shared Jinja2Templates object for all page routers.
templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")
