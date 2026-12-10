"""Small wrapper around the Gemini API: one place for keys, models and retries."""
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

RETRY_CODES = {500, 503, 504}  # temporary server-side problems


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY missing. Add it to your .env file.")
    return genai.Client(api_key=api_key)


def ask(prompt, retries=4, base_delay=2.0):
    """Send a prompt, retrying temporary failures with growing waits (2s, 4s, 8s, 16s).
    If the main model keeps failing and GEMINI_FALLBACK_MODEL is set, try that once."""
    client = get_client()
    models = [os.getenv("GEMINI_MODEL")]
    if os.getenv("GEMINI_FALLBACK_MODEL"):
        models.append(os.getenv("GEMINI_FALLBACK_MODEL"))
    if not models[0]:
        raise SystemExit("GEMINI_MODEL missing. Set it in .env.")

    last_error = None
    for model in models:
        for attempt in range(retries + 1):
            try:
                return client.models.generate_content(model=model, contents=prompt).text
            except errors.APIError as e:
                last_error = e
                if e.code not in RETRY_CODES:
                    raise  # 404 / 429 / bad request: retrying won't help
                if attempt < retries:
                    wait = base_delay * (2 ** attempt)
                    print(f"  [{model}] error {e.code}, retrying in {wait:.0f}s...")
                    time.sleep(wait)
        print(f"  [{model}] gave up after {retries + 1} attempts")
    raise last_error