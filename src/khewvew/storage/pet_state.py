from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


HUNGER_THRESHOLD = 75
HUNGER_INTERVAL_SECONDS = 15 * 60
HUNGER_PER_INTERVAL = 1
FOOD_HUNGER_REDUCTION = 35
SPIDER_HUNGER_REDUCTION = FOOD_HUNGER_REDUCTION
_INITIAL_HUNGER = 35


@dataclass(frozen=True, slots=True)
class PetState:
    hunger: int
    spiders_eaten: int
    last_updated: float

    @property
    def is_hungry(self) -> bool:
        return self.hunger >= HUNGER_THRESHOLD


class PetStateStore:
    def __init__(
        self,
        database_path: str | Path,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._clock = clock
        path_string = str(database_path)
        if path_string != ":memory:":
            path = Path(path_string)
            path.parent.mkdir(parents=True, exist_ok=True)
            path_string = str(path)
        self._connection: sqlite3.Connection | None = sqlite3.connect(path_string)
        self._connection.row_factory = sqlite3.Row
        self._initialize()

    def _initialize(self) -> None:
        connection = self._connection_or_raise()
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS pet_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    hunger INTEGER NOT NULL CHECK (hunger BETWEEN 0 AND 100),
                    spiders_eaten INTEGER NOT NULL CHECK (spiders_eaten >= 0),
                    last_updated REAL NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO pet_state (id, hunger, spiders_eaten, last_updated)
                VALUES (1, ?, 0, ?)
                """,
                (_INITIAL_HUNGER, self._clock()),
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )

    def load(self) -> PetState:
        now = self._clock()
        connection = self._connection_or_raise()
        with connection:
            row = self._advance_hunger(connection, now)
        return self._to_state(row)

    def feed_spider(self) -> PetState:
        return self.feed_food("spider")

    def feed_food(self, food_name: str) -> PetState:
        if not isinstance(food_name, str) or not food_name.strip():
            raise ValueError("food_name must be a non-empty string.")
        now = self._clock()
        connection = self._connection_or_raise()
        with connection:
            current = self._advance_hunger(connection, now)
            hunger = max(0, current["hunger"] - FOOD_HUNGER_REDUCTION)
            spiders_eaten = current["spiders_eaten"] + int(food_name == "spider")
            last_updated = max(now, current["last_updated"])
            connection.execute(
                """
                UPDATE pet_state
                SET hunger = ?, spiders_eaten = ?, last_updated = ?
                WHERE id = 1
                """,
                (hunger, spiders_eaten, last_updated),
            )
        return PetState(hunger, spiders_eaten, last_updated)

    def get_selected_pet(self, default: str = "khewvew") -> str:
        connection = self._connection_or_raise()
        row = connection.execute(
            "SELECT value FROM app_settings WHERE key = 'selected_pet'"
        ).fetchone()
        return default if row is None else str(row["value"])

    def set_selected_pet(self, pet_id: str) -> None:
        if not isinstance(pet_id, str) or not pet_id.strip():
            raise ValueError("pet_id must be a non-empty string.")
        connection = self._connection_or_raise()
        with connection:
            connection.execute(
                """
                INSERT INTO app_settings (key, value)
                VALUES ('selected_pet', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (pet_id,),
            )

    def close(self) -> None:
        connection = self._connection
        if connection is not None:
            connection.close()
            self._connection = None

    def _advance_hunger(self, connection: sqlite3.Connection, now: float) -> sqlite3.Row:
        row = connection.execute(
            "SELECT hunger, spiders_eaten, last_updated FROM pet_state WHERE id = 1"
        ).fetchone()
        if row is None:
            raise RuntimeError("The local pet state row is missing.")

        elapsed = max(0.0, now - row["last_updated"])
        intervals = int(elapsed // HUNGER_INTERVAL_SECONDS)
        if intervals == 0:
            return row

        hunger = min(100, row["hunger"] + intervals * HUNGER_PER_INTERVAL)
        last_updated = row["last_updated"] + intervals * HUNGER_INTERVAL_SECONDS
        connection.execute(
            "UPDATE pet_state SET hunger = ?, last_updated = ? WHERE id = 1",
            (hunger, last_updated),
        )
        updated = connection.execute(
            "SELECT hunger, spiders_eaten, last_updated FROM pet_state WHERE id = 1"
        ).fetchone()
        if updated is None:
            raise RuntimeError("The local pet state row disappeared during update.")
        return updated

    @staticmethod
    def _to_state(row: sqlite3.Row) -> PetState:
        return PetState(
            hunger=row["hunger"],
            spiders_eaten=row["spiders_eaten"],
            last_updated=row["last_updated"],
        )

    def _connection_or_raise(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("PetStateStore is closed.")
        return self._connection
