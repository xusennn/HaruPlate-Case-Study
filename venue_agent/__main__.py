from __future__ import annotations

import argparse
import json

from venue_agent.pipeline import run


def main() -> None:
    parser = argparse.ArgumentParser(description="Screen Klang Valley venues for HaruPlate partnership outreach.")
    parser.add_argument("--llm", choices=["auto", "cache", "openai"], default="auto", help="Use OpenAI, recorded cache, or auto-detect.")
    args = parser.parse_args()
    result = run(llm_mode=args.llm)
    print(json.dumps(result["summary"], indent=2), flush=True)


if __name__ == "__main__":
    main()
