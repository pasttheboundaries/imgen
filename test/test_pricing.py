from app.services.pricing import estimate_cost, price_per_image


def test_estimate_multiplies_by_n():
    assert estimate_cost("gpt-image-1", "1024x1024", "medium", 2) == round(0.044 * 2, 4)


def test_unknown_model_returns_none():
    assert estimate_cost("does-not-exist", "1024x1024", "low", 1) is None


def test_auto_is_conservative():
    # auto quality -> highest tier (high); auto size -> most expensive size
    assert price_per_image("gpt-image-1", "auto", "auto") == 0.263


def test_mini_cheaper_than_full():
    assert price_per_image("gpt-image-1-mini", "1024x1024", "low") < \
        price_per_image("gpt-image-1", "1024x1024", "low")
