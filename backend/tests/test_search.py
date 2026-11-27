URL = "/api/products/search"


async def search(client, **params):
    r = await client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def names(body):
    return [i["name"] for i in body["items"]]


async def product_with_variant(make, name, cat, base="10.00", modifier="0.00"):
    pid = await make.product(name, cat, base)
    await make.variant(pid, modifier)
    return pid


async def test_q_is_case_insensitive_substring(client, make):
    cat = await make.category("Analgesics", "analgesics")
    for n in ("Biogesic", "Tylenol", "PARAGESIC Forte"):
        await product_with_variant(make, n, cat)

    assert sorted(names(await search(client, q="gesic"))) == ["Biogesic", "PARAGESIC Forte"]
    assert sorted(names(await search(client, q="GESIC"))) == ["Biogesic", "PARAGESIC Forte"]
    assert names(await search(client, q="  tyle  ")) == ["Tylenol"]  # trimmed


async def test_empty_q_means_no_filter(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "A", cat)
    await product_with_variant(make, "B", cat)

    assert (await search(client, q="   "))["total"] == 2
    assert (await search(client))["total"] == 2


async def test_wildcards_are_escaped(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "Plain", cat)
    await product_with_variant(make, "100% Pure", cat)
    await product_with_variant(make, "Under_score", cat)
    await product_with_variant(make, "Back\\slash", cat)

    assert names(await search(client, q="%")) == ["100% Pure"]
    assert names(await search(client, q="_")) == ["Under_score"]
    assert names(await search(client, q="\\")) == ["Back\\slash"]
    assert names(await search(client, q="d_r")) == []  # `_` must not act as a single-char wildcard


async def test_category_by_id_and_slug(client, make):
    c1 = await make.category("Analgesics", "analgesics")
    c2 = await make.category("Antibiotics", "antibiotics")
    await product_with_variant(make, "A1", c1)
    await product_with_variant(make, "B1", c2)

    assert names(await search(client, category="analgesics")) == ["A1"]
    assert names(await search(client, category=str(c2))) == ["B1"]
    assert names(await search(client, category="analgesics", q="b")) == []


async def test_unknown_category_is_empty_page(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "A1", cat)

    for value in ("nope", "9999", "99999999999999999999999"):
        body = await search(client, category=value)
        assert body["items"] == [] and body["total"] == 0 and body["total_pages"] == 0


async def test_sort_by_effective_price_both_directions(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "Mid", cat, "20.00")
    await product_with_variant(make, "Cheap", cat, "5.00")
    await product_with_variant(make, "Pricey", cat, "50.00")

    assert names(await search(client)) == ["Cheap", "Mid", "Pricey"]  # default asc
    assert names(await search(client, sort="price_asc")) == ["Cheap", "Mid", "Pricey"]
    assert names(await search(client, sort="price_desc")) == ["Pricey", "Mid", "Cheap"]


async def test_price_ties_broken_by_product_id(client, make):
    cat = await make.category("Analgesics", "analgesics")
    first = await product_with_variant(make, "Zed", cat, "10.00")
    second = await product_with_variant(make, "Abe", cat, "10.00")

    for sort in ("price_asc", "price_desc"):
        ids = [i["id"] for i in (await search(client, sort=sort))["items"]]
        assert ids == [first, second]


async def test_cheapest_variant_selected_incl_negative_modifier(client, make):
    cat = await make.category("Analgesics", "analgesics")
    pid = await make.product("Alpha", cat, "10.00")
    await make.variant(pid, "5.00")
    cheap = await make.variant(pid, "-3.50")
    await make.variant(pid, "0.00")

    body = await search(client)
    assert body["total"] == 1  # one row per product despite three variants
    item = body["items"][0]
    assert item["cheapest_variant"]["id"] == cheap
    assert item["cheapest_variant"]["effective_price"] == "6.50"
    assert item["base_price"] == "10.00"


async def test_sort_uses_cheapest_variant_price(client, make):
    cat = await make.category("Analgesics", "analgesics")
    a = await make.product("A", cat, "10.00")  # cheapest effective 4.00
    await make.variant(a, "-6.00")
    await make.variant(a, "20.00")
    b = await make.product("B", cat, "5.00")  # cheapest effective 5.00
    await make.variant(b, "0.00")

    assert names(await search(client)) == ["A", "B"]


async def test_variant_tie_picks_lowest_variant_id(client, make):
    cat = await make.category("Analgesics", "analgesics")
    pid = await make.product("Alpha", cat)
    first = await make.variant(pid, "1.00")
    await make.variant(pid, "1.00")

    assert (await search(client))["items"][0]["cheapest_variant"]["id"] == first


async def test_products_without_variants_excluded(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "HasVariant", cat)
    await make.product("NoVariant", cat)

    body = await search(client)
    assert names(body) == ["HasVariant"]
    assert body["total"] == 1


async def test_pagination(client, make):
    cat = await make.category("Analgesics", "analgesics")
    for i in range(5):
        await product_with_variant(make, f"P{i}", cat, f"{10 + i}.00")

    p1 = await search(client, page=1, page_size=2)
    assert names(p1) == ["P0", "P1"]
    assert (p1["page"], p1["page_size"], p1["total"], p1["total_pages"]) == (1, 2, 5, 3)
    assert names(await search(client, page=3, page_size=2)) == ["P4"]

    beyond = await search(client, page=9, page_size=2)
    assert beyond["items"] == [] and beyond["total"] == 5 and beyond["total_pages"] == 3


async def test_default_page_size_is_20(client, make):
    cat = await make.category("Analgesics", "analgesics")
    for i in range(21):
        await product_with_variant(make, f"P{i:02d}", cat, f"{10 + i}.00")

    body = await search(client)
    assert body["page_size"] == 20 and len(body["items"]) == 20
    assert body["total"] == 21 and body["total_pages"] == 2


async def test_response_shape(client, make):
    cat = await make.category("Analgesics", "analgesics")
    await product_with_variant(make, "Alpha", cat, "5.5")

    item = (await search(client))["items"][0]
    assert set(item) == {
        "id", "name", "generic_name", "category", "manufacturer",
        "requires_prescription", "image_url", "base_price", "cheapest_variant",
    }
    assert item["category"] == {"id": cat, "name": "Analgesics", "slug": "analgesics"}
    assert item["base_price"] == "5.50"
    assert item["image_url"] is None
    assert set(item["cheapest_variant"]) == {"id", "sku", "label", "effective_price"}


async def test_invalid_params_422(client):
    for params in ({"sort": "newest"}, {"page": 0}, {"page_size": 0}, {"page_size": 101}, {"page": "x"}):
        r = await client.get(URL, params=params)
        assert r.status_code == 422, params


async def test_nul_byte_rejected_422(client):
    # CR-029: Postgres text cannot hold NUL (0x00); it must be a validation error, not a 500.
    for params in ({"q": "\x00"}, {"q": "a\x00b"}, {"category": "\x00"}, {"category": "anal\x00gesics"}):
        r = await client.get(URL, params=params)
        assert r.status_code == 422, params
