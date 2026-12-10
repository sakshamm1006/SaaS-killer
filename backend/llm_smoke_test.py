"""Smoke test: can we reach the LLM and get a clean answer?"""
from google.genai import errors

from llm_client import ask

prompt = (
    "A bank statement line reads: 'INTUIT*QBOOKS ONLINE'. "
    "Which software product is this a charge for? Answer in one short sentence."
)

try:
    print(ask(prompt))
except errors.APIError as e:
    print(f"API error {e.code}: {str(e.message)[:300]}")
    raise SystemExit(1)