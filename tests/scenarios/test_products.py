"""Scenario: product search in an online shop.

A customer types "warm waterproof jacket" and the shop shows matching products. Unlike chat
memory, this data has no users: everyone searches the same catalogue. It also leans on number and
yes/no filters (price, in stock), which memory barely uses.

Vector meaning, one number per idea: [warm, waterproof, sporty]
"""

from collections.abc import Callable

import pytest

from caucel import Attr, Field, Vector, VectorModel


class Product(VectorModel, collection="caucel_test_products"):
    name: Attr[str]
    category: Attr[str] = Field(index=True)
    price: Attr[float] = Field(index=True)
    in_stock: Attr[bool] = Field(index=True)
    colors: Attr[list[str]] = Field(default_factory=list)
    rating: Attr[float | None] = Field(default=None)
    embedding: list[float] = Vector(3)


WARM_WATERPROOF_JACKET = [0.8, 0.8, 0.0]


@pytest.fixture
def catalogue(fresh: Callable[[type[VectorModel]], None]) -> None:
    fresh(Product)
    Product.save_many(
        [
            Product(id="rain-jacket", name="Rain jacket", category="jackets", price=89.0,
                    in_stock=True, colors=["blue", "black"], rating=4.5, embedding=[0.7, 0.9, 0.1]),
            Product(id="down-parka", name="Down parka", category="jackets", price=149.0,
                    in_stock=True, colors=["black"], rating=4.8, embedding=[1.0, 0.2, 0.0]),
            Product(id="umbrella", name="Umbrella", category="accessories", price=19.5,
                    in_stock=True, colors=["red"], rating=4.1, embedding=[0.0, 1.0, 0.0]),
            Product(id="wool-hat", name="Wool hat", category="accessories", price=25.0,
                    in_stock=False, colors=["grey"], rating=4.3, embedding=[0.9, 0.0, 0.0]),
            Product(id="running-shorts", name="Running shorts", category="sportswear",
                    price=30.0, in_stock=True, colors=["black"], embedding=[0.0, 0.0, 1.0]),
        ]
    )  # fmt: skip


def names(products: object) -> list[str]:
    return [product.id for product in products]  # type: ignore[attr-defined]


pytestmark = pytest.mark.usefixtures("catalogue")


def test_everyone_searches_the_same_catalogue() -> None:
    """No user filter needed: the best match for 'warm waterproof jacket' is the rain jacket."""
    assert Product.search(vector=WARM_WATERPROOF_JACKET).first().id == "rain-jacket"  # type: ignore[union-attr]


def test_search_with_a_budget() -> None:
    """'Something warm or waterproof, under 50 euros, that I can buy today.'"""
    results = (
        Product.search(vector=WARM_WATERPROOF_JACKET)
        .where(Product.price.between(10, 50) & (Product.in_stock == True))  # noqa: E712
        .min_score(0.5)
    )
    # The wool hat matches the meaning and the budget, but it's sold out.
    assert names(results) == ["umbrella"]


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (lambda: Product.in_stock == False, {"wool-hat"}),  # noqa: E712
        (lambda: Product.price < 25, {"umbrella"}),
        (lambda: Product.price <= 25, {"umbrella", "wool-hat"}),
        (lambda: Product.price == 89, {"rain-jacket"}),
        (lambda: Product.price > 100, {"down-parka"}),
        (lambda: Product.category.in_(["jackets", "sportswear"]),
         {"rain-jacket", "down-parka", "running-shorts"}),
        (lambda: Product.colors.contains("black"), {"rain-jacket", "down-parka", "running-shorts"}),
        (lambda: Product.rating.is_null(), {"running-shorts"}),
        (lambda: (Product.category == "jackets") & (Product.price < 100), {"rain-jacket"}),
        (lambda: ~(Product.category == "accessories"),
         {"rain-jacket", "down-parka", "running-shorts"}),
    ],
    ids=[
        "out of stock", "price <", "price <=", "price == whole number", "price >",
        "category in_", "colors contains", "no rating", "and", "not",
    ],
)  # fmt: skip
def test_shop_filters(condition, expected) -> None:  # type: ignore[no-untyped-def]
    assert set(names(Product.query().where(condition()))) == expected


def test_sort_by_price() -> None:
    cheapest_first = Product.query().order_by(Product.price)
    assert names(cheapest_first) == [
        "umbrella", "wool-hat", "running-shorts", "rain-jacket", "down-parka"
    ]  # fmt: skip
    assert names(Product.query().order_by(Product.price, descending=True).limit(1)) == [
        "down-parka"
    ]


def test_a_sale_changes_one_product() -> None:
    parka = Product.query().get("down-parka")
    parka.price = 119.0
    parka.save()
    assert Product.query().get("down-parka").price == 119.0
    assert Product.query().count() == 5


def test_a_category_sells_out() -> None:
    sold_out = Product.update(in_stock=False).where(Product.category == "accessories").run()
    assert sold_out == 2
    sold_out_now = Product.query().where(Product.in_stock == False)  # noqa: E712
    assert set(names(sold_out_now)) == {"umbrella", "wool-hat"}
