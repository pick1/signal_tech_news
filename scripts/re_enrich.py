#!/usr/bin/env python3
"""Re-run enrichment (entity extraction + GitHub search) on entries that lack github_results."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from signald.db import load_entries, update_entry
from signald.enricher import enrich


def main():
    entries = sorted(load_entries(), key=lambda e: e.get("created_at") or "")
    total = len(entries)
    print(f"Loaded {total} entries")
    updated = skipped = errors = 0

    for i, e in enumerate(entries, 1):
        doc_id = e.get("doc_id")
        title = (e.get("title") or "untitled")[:60]
        if not doc_id:
            print(f"  ! [{i}/{total}] no doc_id, skipping: {title}")
            errors += 1
            continue
        existing = e.get("enrichment") if isinstance(e.get("enrichment"), dict) else {}
        if existing.get("github_results"):
            skipped += 1
            continue
        print(f"\n── [{i}/{total}] {title} ──")

        text = e.get("summary") or ""
        analysis = {k: e.get(k) or "" for k in
                    ("title", "summary", "verdict", "implementability", "opencode_fit", "category")}
        analysis["tags"] = e.get("tags") or []

        t0 = time.time()
        try:
            result = enrich(text, analysis, provider="openai") or {}
            gh = result.get("github_results") or []
            names = ", ".join(r.get("full_name", "?") for r in gh[:3])
            print(f"  {'✓' if gh else '-'} {len(gh)} repos ({time.time() - t0:.0f}s) {names}")
            result["enriched_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            if update_entry(doc_id, {"enrichment": result}):
                updated += 1
            else:
                print("  ✗ update matched no row")
                errors += 1
        except Exception as ex:
            print(f"  ✗ failed ({time.time() - t0:.0f}s): {ex}")
            errors += 1

    print(f"\n{'=' * 50}\nDone: {updated} updated, {skipped} skipped, {errors} errors")


if __name__ == "__main__":
    main()
