"""Tools the agent may call. Both are local and fictional so the repo is safe to publish."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


class ProfileStore:
    """Consent-gated access to a user's connected data.

    The store never returns a value unless the caller proves the matching consent
    scope was granted. That keeps the privacy rule in code, not in a prompt.
    """

    def __init__(self, directory: Path | None = None):
        self.directory = directory or DATA / "profiles"

    def _load(self, user_id: str) -> dict | None:
        path = self.directory / f"{user_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def read(self, user_id: str, field: str, consent: set[str], scope: str):
        """Return (value, status). status is ok, no_consent, or not_found."""
        profile = self._load(user_id)
        if profile is None or field not in profile:
            return None, "not_found"
        if scope not in consent:
            return None, "no_consent"
        return profile[field], "ok"


class ReferenceLookup:
    """Grounding source: short, general, non-clinical statements with stable ids."""

    def __init__(self, path: Path | None = None):
        self.entries = json.loads((path or DATA / "reference" / "general_notes.json").read_text())

    def search(self, intent: str, known: dict[str, str], limit: int = 3) -> list[dict]:
        haystack = " ".join(str(v).lower() for v in known.values())
        hits = []
        for entry in self.entries:
            if intent not in entry["intents"]:
                continue
            keywords = entry.get("keywords")
            if keywords and not any(k in haystack for k in keywords):
                continue
            hits.append(entry)
        return hits[:limit]


class Tools:
    def __init__(self, profiles: ProfileStore | None = None, reference: ReferenceLookup | None = None):
        self.profiles = profiles or ProfileStore()
        self.reference = reference or ReferenceLookup()
