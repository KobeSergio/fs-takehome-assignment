"""GET /api/categories (CR-035)."""
URL = "/api/categories"


async def test_lists_all_categories_by_name(client, make):
    vit = await make.category("Vitamins", "vitamins")
    ana = await make.category("Analgesics", "analgesics")
    cough = await make.category("Cough & Cold", "cough-and-cold")

    r = await client.get(URL)

    assert r.status_code == 200
    assert r.json() == {
        "items": [
            {"id": ana, "name": "Analgesics", "slug": "analgesics"},
            {"id": cough, "name": "Cough & Cold", "slug": "cough-and-cold"},
            {"id": vit, "name": "Vitamins", "slug": "vitamins"},
        ]
    }


async def test_includes_categories_without_products(client, make):
    used = await make.category("Analgesics", "analgesics")
    await make.category("Antifungals", "antifungals")  # no products
    await make.variant(await make.product("Biogesic", used))

    slugs = [c["slug"] for c in (await client.get(URL)).json()["items"]]

    assert slugs == ["analgesics", "antifungals"]


async def test_empty_table_returns_empty_list(client):
    r = await client.get(URL)

    assert r.status_code == 200
    assert r.json() == {"items": []}


async def test_unknown_query_params_are_ignored(client, make):
    await make.category("Analgesics", "analgesics")

    r = await client.get(URL, params={"page": "abc", "limit": "-1"})

    assert r.status_code == 200
    assert len(r.json()["items"]) == 1


async def test_rejects_write_methods(client):
    for method in ("POST", "PUT", "DELETE"):
        r = await client.request(method, URL)
        assert r.status_code == 405, method


async def test_category_by_id_path_is_not_found(client, make):
    cid = await make.category("Analgesics", "analgesics")

    r = await client.get(f"{URL}/{cid}")

    assert r.status_code == 404
