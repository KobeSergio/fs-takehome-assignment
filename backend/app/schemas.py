"""Response models. Money is serialized as a 2-decimal string to keep exact values."""
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

Money = Annotated[Decimal, PlainSerializer(lambda d: f"{d:.2f}", return_type=str, when_used="json")]


class BestsellerProduct(BaseModel):
    rank: int
    product_id: int
    product_name: str
    units_sold: int


class BestsellerCategory(BaseModel):
    category_id: int
    category_name: str
    category_slug: str
    products: list[BestsellerProduct]


class BestsellersResponse(BaseModel):
    window_days: int
    limit: int
    categories: list[BestsellerCategory]


class CategoryRef(BaseModel):
    id: int
    name: str
    slug: str


class CategoriesResponse(BaseModel):
    items: list[CategoryRef]


class ManufacturerRef(BaseModel):
    id: int
    name: str


class VariantRef(BaseModel):
    id: int
    sku: str
    label: str
    effective_price: Money


class ProductOut(BaseModel):
    id: int
    name: str
    generic_name: str
    category: CategoryRef
    manufacturer: ManufacturerRef
    requires_prescription: bool
    image_url: str | None
    base_price: Money
    cheapest_variant: VariantRef


class SearchResponse(BaseModel):
    items: list[ProductOut]
    page: int
    page_size: int
    total: int
    total_pages: int
