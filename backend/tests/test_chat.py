"""Chat endpoint tests: no network, no model download. Embedder and LLM are injected via dependency overrides."""
import os

import pytest
from sqlalchemy import text

from app.main import app
from app.routers.chat import get_embedder, get_generator, reset_rate_limit

DIM = 384


def vec(i: int) -> list[float]:
    v = [0.0] * DIM
    v[i] = 1.0
    return v


def literal(v: list[float]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


@pytest.fixture
def query_axis():
    """Which axis the fake embedder maps every query onto."""
    return {"i": 0}


@pytest.fixture(autouse=True)
def fakes(query_axis):
    async def fake_embedder(_text: str) -> list[float]:
        return vec(query_axis["i"])

    app.dependency_overrides[get_embedder] = lambda: fake_embedder
    app.dependency_overrides[get_generator] = lambda: None
    reset_rate_limit()
    yield
    app.dependency_overrides.pop(get_embedder, None)
    app.dependency_overrides.pop(get_generator, None)


async def add_product(make, engine, name, axis, stock, rx=False, cat=None):
    cat = cat or await make.category(f"Pain {name}", f"pain-{name.lower()}")
    pid = await make.product(name, cat, "10.00")
    if rx:
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE products SET requires_prescription = true WHERE id = :i"), {"i": pid})
    vid = await make.variant(pid, "2.50")
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE product_variants SET stock_quantity = :s WHERE id = :v"), {"s": stock, "v": vid})
        await conn.execute(
            text("INSERT INTO product_embeddings (product_id, content, embedding) VALUES (:p, :c, CAST(:e AS vector))"),
            {"p": pid, "c": name, "e": literal(vec(axis))},
        )
    return pid


def ask(client, content="something for headache"):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": content}]})


async def test_retrieval_excludes_out_of_stock_and_orders_by_similarity(client, make, engine):
    near_oos = await add_product(make, engine, "NearOutOfStock", 0, stock=0)
    best = await add_product(make, engine, "Best", 0, stock=5)
    far = await add_product(make, engine, "Far", 1, stock=3)
    r = await ask(client)
    assert r.status_code == 200
    body = r.json()
    ids = [p["id"] for p in body["products"]]
    assert near_oos not in ids
    assert ids[0] == best and far in ids
    assert body["products"][0]["in_stock_units"] == 5
    assert body["products"][0]["cheapest_price"] == "12.50"
    assert body["mode"] == "retrieval_only"


async def test_top_k_limit(client, make, engine):
    for i in range(7):
        await add_product(make, engine, f"P{i}", i, stock=1)
    assert len((await ask(client)).json()["products"]) == 5


async def test_rx_flag_in_products_and_reply(client, make, engine):
    await add_product(make, engine, "RxDrug", 0, stock=2, rx=True)
    await add_product(make, engine, "OtcDrug", 1, stock=2)
    body = (await ask(client)).json()
    flags = {p["name"]: p["requires_prescription"] for p in body["products"]}
    assert flags == {"RxDrug": True, "OtcDrug": False}
    assert "requires a prescription" in body["reply"]
    assert "pharmacist" in body["reply"]


async def test_no_matches_still_answers(client):
    body = (await ask(client)).json()
    assert body["products"] == [] and body["mode"] == "retrieval_only"
    assert "couldn't find" in body["reply"]


async def test_llm_mode_uses_generator(client, make, engine):
    await add_product(make, engine, "Best", 0, stock=5)
    seen = {}

    async def gen(messages, products, descriptions):
        seen["names"] = [p.name for p in products]
        return "LLM says hi"

    app.dependency_overrides[get_generator] = lambda: gen
    body = (await ask(client)).json()
    assert body["mode"] == "llm" and body["reply"] == "LLM says hi"
    assert seen["names"] == ["Best"]


async def test_llm_failure_falls_back(client, make, engine):
    await add_product(make, engine, "Best", 0, stock=5)

    async def boom(*_):
        raise RuntimeError("api down")

    app.dependency_overrides[get_generator] = lambda: boom
    body = (await ask(client)).json()
    assert body["mode"] == "retrieval_only" and "Best" in body["reply"]


def test_generator_absent_without_key(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "anthropic_api_key", None)
    app.dependency_overrides.pop(get_generator, None)
    assert get_generator() is None
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    assert get_generator() is not None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"messages": []},
        {"messages": [{"role": "assistant", "content": "hi"}]},  # last must be user
        {"messages": [{"role": "user", "content": "   "}]},  # blank
        {"messages": [{"role": "system", "content": "x"}]},  # bad role
        {"messages": [{"role": "user", "content": "x" * 2001}]},  # too long
        {"messages": [{"role": "user", "content": "x"}] * 21},  # too many
    ],
)
async def test_validation_422(client, payload):
    assert (await client.post("/api/chat", json=payload)).status_code == 422


async def test_rate_limit_429(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "chat_rate_limit_per_minute", 3)
    codes = [(await ask(client)).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = await ask(client)
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1


async def test_rate_limit_disabled_with_zero(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "chat_rate_limit_per_minute", 0)
    assert [(await ask(client)).status_code for _ in range(12)] == [200] * 12


async def test_history_sent_to_llm_is_capped(client, make, engine, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "chat_history_max_chars", 4500)
    await add_product(make, engine, "Best", 0, stock=5)
    seen = {}

    async def gen(messages, products, descriptions):
        seen["messages"] = messages
        return "ok"

    app.dependency_overrides[get_generator] = lambda: gen
    roles = ["user", "assistant"] * 9 + ["user"]  # 19 messages of 2000 chars, alternating, last from the user
    msgs = [{"role": r, "content": f"{i:02d}" + "x" * 1998} for i, r in enumerate(roles)]
    r = await client.post("/api/chat", json={"messages": msgs})
    assert r.status_code == 200 and r.json()["mode"] == "llm"
    sent = seen["messages"]
    assert sum(len(m.content) for m in sent) <= 4500
    assert sent[-1].content.startswith("18") and sent[0].role == "user"
    assert [m.content[:2] for m in sent] == ["18"]  # "16"+"17"+"18" = 6000 > 4500; "17" alone is an assistant lead


def test_trim_history_message_count(monkeypatch):
    from app.chat import ChatMessage, trim_history
    from app.config import settings

    monkeypatch.setattr(settings, "chat_history_max_messages", 3)
    msgs = [ChatMessage(role=r, content=f"m{i}") for i, r in enumerate(["user", "assistant"] * 3 + ["user"])]
    assert [m.content for m in trim_history(msgs)] == ["m4", "m5", "m6"]


@pytest.mark.skipif(not os.environ.get("RUN_EMBED_TESTS"), reason="downloads the fastembed model; set RUN_EMBED_TESTS=1")
def test_real_embedder_dimension():
    from app import embed

    assert len(embed.embed_query_sync("something for headache")) == DIM
