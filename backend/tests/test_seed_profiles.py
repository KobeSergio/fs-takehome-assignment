"""Seed profiles (CR-033). Builds rows in memory only; no database needed."""
import random
from datetime import UTC, datetime

from faker import Faker

from seed.__main__ import PROFILES, SEED, build

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)


def counts(profile) -> dict[str, int]:
    random.seed(SEED)
    Faker.seed(SEED)
    return {t: len(rows) for t, rows in build(Faker(), NOW, profile).items()}


def test_default_profile_is_unchanged():
    c = counts(PROFILES["default"])
    assert (c["manufacturers"], c["products"], c["orders"]) == (25, 1_000, 20_000)
    assert c["product_variants"] == 2_388 and c["order_items"] == 86_541
    assert sum(c.values()) == 109_972


def test_x10_profile_is_ten_times_the_brief():
    d, x = PROFILES["default"], PROFILES["x10"]
    assert (x.manufacturers, x.products, x.orders) == (10 * d.manufacturers, 10 * d.products, 10 * d.orders)
    choices, weights = x.items_per_order
    mean = sum(c * w for c, w in zip(choices, weights))
    assert abs(sum(weights) - 1) < 1e-9
    assert 3.7 <= mean <= 3.8  # 200k orders x ~3.75 lines = ~750k order items, the brief's 75k x 10
