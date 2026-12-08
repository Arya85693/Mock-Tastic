"""Shared code for the Mock-Tastic data pipeline.

settings.py            folder locations, API keys from .env, the list of data sources
http_cache.py          download helper that saves every answer so it is fetched only once
utils.py               name matching, title formatting, dates, JSON files
parse_measurements.py  "1 1/2 oz gin" -> gin, 45 ml
clean_ingredients.py   name cleanup, aliases, alcoholic or not, ingredient type
classify_drinks.py     category, flavor profile and difficulty rules
"""
