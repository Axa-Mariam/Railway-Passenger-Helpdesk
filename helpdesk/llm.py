import os
import time
from typing import Any, Optional
from dotenv import load_dotenv

load_dotenv()

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover
    genai = None


def get_gemini_client() -> Optional[Any]:
    """Initializes and returns the Gemini API client when configured."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or genai is None:
        return None
    return genai.Client(api_key=api_key)


def generate_content_with_retry(
    prompt: str,
    model: str = "gemini-2.5-flash",
    max_retries: int = 3,
    backoff_factor: float = 2.0,
) -> Any:
    """Calls Gemini API with wait-and-retry logic for transient 503 / rate-limit errors."""
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("Gemini client unavailable or GEMINI_API_KEY is missing.")

    delay = 2.0
    for attempt in range(max_retries):
        try:
            return client.models.generate_content(
                model=model,
                contents=prompt,
            )
        except Exception as exc:
            err_msg = str(exc)
            is_transient = (
                "503" in err_msg
                or "UNAVAILABLE" in err_msg
                or "RESOURCE_EXHAUSTED" in err_msg
            )
            if is_transient and attempt < max_retries - 1:
                print(
                    f"[Warning] Gemini API busy (Attempt {attempt + 1}/{max_retries}). "
                    f"Retrying in {delay}s..."
                )
                time.sleep(delay)
                delay *= backoff_factor
            else:
                raise