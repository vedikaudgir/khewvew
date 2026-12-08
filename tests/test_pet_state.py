from khewvew.storage.pet_state import (
    HUNGER_INTERVAL_SECONDS,
    HUNGER_THRESHOLD,
    PetStateStore,
)


def test_hunger_accrues_and_survives_reopening_store(tmp_path) -> None:
    current_time = [1_000.0]
    database = tmp_path / "pet.sqlite3"
    store = PetStateStore(database, clock=lambda: current_time[0])
    assert store.load().hunger == 35

    current_time[0] += 41 * HUNGER_INTERVAL_SECONDS
    hungry = store.load()
    assert hungry.hunger == 76
    assert hungry.is_hungry
    store.close()

    reopened = PetStateStore(database, clock=lambda: current_time[0])
    persisted = reopened.load()
    assert persisted.hunger == 76
    assert persisted.spiders_eaten == 0
    reopened.close()


def test_spider_feeding_reduces_hunger_and_persists_count(tmp_path) -> None:
    current_time = [2_000.0]
    database = tmp_path / "pet.sqlite3"
    store = PetStateStore(database, clock=lambda: current_time[0])
    current_time[0] += (HUNGER_THRESHOLD - 35) * HUNGER_INTERVAL_SECONDS
    assert store.load().is_hungry

    fed = store.feed_spider()

    assert fed.hunger == 40
    assert fed.spiders_eaten == 1
    store.close()

    reopened = PetStateStore(database, clock=lambda: current_time[0])
    persisted = reopened.load()
    assert persisted.hunger == 40
    assert persisted.spiders_eaten == 1
    reopened.close()


def test_feeding_is_available_at_zero_hunger_and_clock_rollback_is_safe(tmp_path) -> None:
    current_time = [3_000.0]
    store = PetStateStore(tmp_path / "pet.sqlite3", clock=lambda: current_time[0])
    current_time[0] += 100 * HUNGER_INTERVAL_SECONDS
    full_hunger = store.load()
    assert full_hunger.hunger == 100

    fed = store.feed_spider()
    assert fed.hunger == 65
    current_time[0] -= 200 * HUNGER_INTERVAL_SECONDS
    rolled_back = store.load()
    assert rolled_back.hunger == 65
    assert store.feed_spider().last_updated == rolled_back.last_updated
    store.close()
