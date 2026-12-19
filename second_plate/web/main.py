"""Start with: uvicorn second_plate.web.main:app"""
from second_plate.config import BASE_URL, klaviyo_from_env
from second_plate.store import Store
from second_plate.web.app import create_app

app = create_app(Store("second_plate.db"), klaviyo_from_env(), BASE_URL)
