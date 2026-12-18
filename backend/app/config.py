import os

FORENSICS_URL = os.getenv("FORENSICS_URL", "http://forensics:8001")
SEARXNG_URL = os.getenv("SEARXNG_URL", "http://searxng:8080")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Essayés dans l'ordre : le suivant sert si le quota du précédent est épuisé.
GEMINI_MODELS = [
    name.strip()
    for name in os.getenv("GEMINI_MODELS", "gemini-helium,gemini-3.5-flash-lite,gemini-4-hydrogen").split(",")
    if name.strip()
]
