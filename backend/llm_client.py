"""Small wrapper around the Gemini API: one place for keys, models and retries."""
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

RETRY_CODES = {429, 500, 503, 504}  # rate limits and temporary server problems


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY missing. Add it to your .env file.")
    return genai.Client(api_key=api_key)


def _should_retry(e):
    if e.code not in RETRY_CODES:
        return False
    # 'limit: 0' means this model has no quota at all; waiting never helps
    if e.code == 429 and "limit: 0" in str(getattr(e, "message", "")):
        return False
    return True


def ask(prompt, retries=4, base_delay=2.0):
    """Send a prompt, retrying temporary failures with growing waits.
    Rate limits (429) wait at least 20s, because per-minute quotas need time to reset.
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
                if not _should_retry(e):
                    raise  # 404 / bad request / zero quota: retrying won't help
                if attempt < retries:
                    wait = base_delay * (2 ** attempt)
                    if e.code == 429:
                        wait = max(wait, 20)
                    print(f"  [{model}] error {e.code}, retrying in {wait:.0f}s...")
                    time.sleep(wait)
        print(f"  [{model}] gave up after {retries + 1} attempts")
    raise last_error