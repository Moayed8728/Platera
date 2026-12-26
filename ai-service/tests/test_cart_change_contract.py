from test_cart_quote_proposal import BUSINESS, FIXTURE, validator

CART = validator(BUSINESS + "CartChange")


def test_cart_accepts_exactly_one_of_items_and_a_confirmed_quote():
    confirmation = FIXTURE["confirmation"]
    items = {"items": FIXTURE["cart"]["items"]}
    CART.validate(confirmation)
    CART.validate(items)
    CART.validate({"items": []})
    assert not CART.is_valid({})
    assert not CART.is_valid(confirmation | items)
    assert not CART.is_valid(confirmation | {"confirmed": False})
