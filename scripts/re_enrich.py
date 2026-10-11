#!/usr/bin/env python3
"""Re-run enrichment on all existing Signal entries using the fixed LLM chain.

Reads every entry from signal.json, re-runs enrichment (entity extraction
→ GitHub search → synthesis), and updates the enrichment field in-place.

Usage:
  cd /home/dp/projects/signal
  source venv/bin/activate
  python scripts/re_enrich.py
"""

import json
import sys
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "signal.json"
sys.path.insert(0, str(DB_PATH.parent.parent))

from signald.enricher import enrich


def main():
    db_path = DB_PATH
    if not db_path.exists():
        print(f"DB not found: {db_path}")
        sys.exit(1)

    with open(db_path) as f:
        db = json.load(f)

    entries = db.get("_default", {})
    total = len(entries)
    print(f"Loaded {total} entries")

    updated = 0
    skipped = 0
    errors = 0

    for key, entry in sorted(entries.items(), key=lambda x: x[1].get("created_at", "")):
        entry_id = entry.get("id", key)
        title = entry.get("title", "untitled")[:60]

        # Skip if already has enrichment with repos
        existing_enrich = entry.get("enrichment", {}) or {}
        if existing_enrich.get("github_results"):
            print(f"  - [{key}/{total}] already enriched, skipping")
            skipped += 1
            continue
        print(f"\n── [{key}/{total}] {title} ──")

        # Build enrichment input from stored analysis data
        text = entry.get("summary", "")  # use summary as content
        analysis = {
            "title": entry.get("title", ""),
            "summary": entry.get("summary", ""),
            "tags": entry.get("tags", []),
            "verdict": entry.get("verdict", ""),
            "implementability": entry.get("implementability", ""),
            "opencode_fit": entry.get("opencode_fit", ""),
            "category": entry.get("category", ""),
        }

        t0 = time.time()
        try:
            result = enrich(text, analysis, provider="openai")
            elapsed = time.time() - t0

            if result and result.get("github_results"):
                repo_count = len(result["github_results"])
                names = [r.get("full_name", "?") for r in result["github_results"][:3]]
                print(f"  ✓ {repo_count} repos found ({elapsed:.0f}s): {', '.join(names)}")
            else:
                print(f"  - no repos found ({elapsed:.0f}s)")

            entry["enrichment"] = result or {}
            entry["enriched_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            updated += 1

        except Exception as e:
            elapsed = time.time() - t0
            print(f"  ✗ failed ({elapsed:.0f}s): {e}")
            errors += 1

        # Save incrementally every 5 entries
        if updated % 5 == 0:
            with open(db_path, "w") as f:
                json.dump(db, f, indent=2)
            print(f"  [saved checkpoint at {updated} updates]")

    # Final save
    with open(db_path, "w") as f:
        json.dump(db, f, indent=2)

    print(f"\n{'='*50}")
    print(f"Done: {updated} updated, {skipped} skipped, {errors} errors")
    print(f"DB saved to {db_path}")


if __name__ == "__main__":
    main()
