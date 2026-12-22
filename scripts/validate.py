#!/usr/bin/env python3
"""Validates the gac calendar feed (schema 1).

Usage: python scripts/validate.py [calendar.json]
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ALLOWED_TYPES = {
    "FP1",
    "FP2",
    "FP3",
    "SPRINT_QUALI",
    "SPRINT",
    "QUALIFYING",
    "RACE",
}
ROUND_ID = re.compile(r"^[a-z0-9_]+$")
UTC_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def validate(data: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["root must be an object"]

    if data.get("schema") != 1:
        fail(errors, "schema must be 1")

    updated = data.get("updatedAt")
    if not isinstance(updated, str) or not UTC_STAMP.match(updated):
        fail(errors, "updatedAt must be an ISO-8601 UTC timestamp like 2026-03-01T12:00:00Z")

    seasons = data.get("seasons")
    if not isinstance(seasons, dict) or not seasons:
        fail(errors, "seasons must be a non-empty object")
        return errors

    for year_key, rounds in seasons.items():
        if not re.fullmatch(r"\d{4}", str(year_key)):
            fail(errors, f"season key {year_key!r} must be a four-digit year")
            continue
        year = int(year_key)
        if not isinstance(rounds, list):
            fail(errors, f"{year}: value must be a list of rounds")
            continue

        seen_rounds: set[int] = set()
        for index, race in enumerate(rounds):
            where = f"{year}[{index}]"
            if not isinstance(race, dict):
                fail(errors, f"{where}: round must be an object")
                continue

            season = race.get("season")
            if season != year:
                fail(errors, f"{where}: season {season!r} does not match key {year}")

            rnd = race.get("round")
            if not isinstance(rnd, int) or rnd < 1:
                fail(errors, f"{where}: round must be a positive integer")
            elif rnd in seen_rounds:
                fail(errors, f"{where}: duplicate round {rnd}")
            else:
                seen_rounds.add(rnd)
            where = f"{year} R{rnd}"

            for field in ("raceName", "circuitId", "circuitName", "country", "locality"):
                value = race.get(field)
                if not isinstance(value, str) or not value.strip():
                    fail(errors, f"{where}: {field} must be a non-empty string")
            circuit_id = race.get("circuitId")
            if isinstance(circuit_id, str) and not ROUND_ID.match(circuit_id):
                fail(errors, f"{where}: circuitId {circuit_id!r} must be lowercase letters, digits or _")

            sessions = race.get("sessions")
            if not isinstance(sessions, list) or not sessions:
                fail(errors, f"{where}: sessions must be a non-empty list")
                continue

            seen_types: set[str] = set()
            previous = None
            for s_index, session in enumerate(sessions):
                s_where = f"{where} session[{s_index}]"
                if not isinstance(session, dict):
                    fail(errors, f"{s_where}: must be an object")
                    continue
                kind = session.get("type")
                if kind not in ALLOWED_TYPES:
                    fail(errors, f"{s_where}: unknown type {kind!r}")
                elif kind in seen_types:
                    fail(errors, f"{s_where}: duplicate type {kind}")
                else:
                    seen_types.add(kind)

                start = session.get("startUtc")
                if not isinstance(start, str) or not UTC_STAMP.match(start):
                    fail(errors, f"{s_where}: startUtc must be an ISO-8601 UTC timestamp")
                    continue
                try:
                    parsed = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ")
                except ValueError:
                    fail(errors, f"{s_where}: startUtc {start!r} is not a valid date")
                    continue
                if previous is not None and parsed < previous:
                    fail(errors, f"{s_where}: sessions must be sorted by startUtc")
                previous = parsed

    return errors


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "calendar.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = validate(data)
    if errors:
        print(f"{path}: {len(errors)} problem(s)")
        for error in errors:
            print(" -", error)
        return 1

    seasons = data["seasons"]
    rounds = sum(len(v) for v in seasons.values())
    sessions = sum(len(r["sessions"]) for v in seasons.values() for r in v)
    print(f"{path}: OK — {len(seasons)} season(s), {rounds} rounds, {sessions} sessions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
