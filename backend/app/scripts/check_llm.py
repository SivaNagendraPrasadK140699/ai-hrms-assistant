"""Check that the configured LLM is reachable and answering.

Usage (from the backend/ folder, with the venv active):
    python -m app.scripts.check_llm
    python -m app.scripts.check_llm "What is a probation period?"
"""

import sys
import time

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.llm.llm_service import LLMError, LLMService


def main() -> None:
    setup_logging("INFO")  # show LLMService's log lines (errors, timing)
    settings = get_settings()
    question = " ".join(sys.argv[1:]) or "Reply with one short sentence: what does an HR assistant do?"

    print(f"Server : {settings.llm_base_url}")
    print(f"Model  : {settings.llm_model}")
    print(f"Timeout: {settings.llm_timeout_seconds}s")
    print(f"Asking : {question}\n")

    started = time.perf_counter()
    try:
        reply = LLMService(settings).generate([{"role": "user", "content": question}])
    except LLMError as exc:
        sys.exit(f"\nFAILED ({type(exc).__name__}): {exc.user_message}\nSee the log line above for details.")

    print(f"Reply ({time.perf_counter() - started:.1f}s):\n{reply}")


if __name__ == "__main__":
    main()
