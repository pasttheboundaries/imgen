"""
Cost estimation for OpenAI image generation.

Static per-image price table (USD). OpenAI bills gpt-image generations by tokens,
but publishes an effective per-image price by model x quality x size — that table is
what we use both for the pre-generation estimate and for the recorded actual cost
(price x number of images returned). Exact token billing may differ by a few percent.

SOURCE (confirm against the live pricing page before deploy):
  https://platform.openai.com/docs/pricing  (image models)
  values below collected 2026-06 — TODO: verify and add gpt-image-1.5 / gpt-image-2.
"""

SIZES = ["1024x1024", "1536x1024", "1024x1536", "auto"]
QUALITIES = ["low", "medium", "high", "auto"]

# PRICING[model][quality][size] = USD per image
PRICING = {
    "gpt-image-1": {
        "low":    {"1024x1024": 0.0116, "1536x1024": 0.017,  "1024x1536": 0.017},
        "medium": {"1024x1024": 0.044,  "1536x1024": 0.066,  "1024x1536": 0.066},
        "high":   {"1024x1024": 0.175,  "1536x1024": 0.263,  "1024x1536": 0.263},
    },
    "gpt-image-1-mini": {
        "low":    {"1024x1024": 0.005,  "1536x1024": 0.006,  "1024x1536": 0.006},
        "medium": {"1024x1024": 0.011,  "1536x1024": 0.015,  "1024x1536": 0.015},
        "high":   {"1024x1024": 0.040,  "1536x1024": 0.060,  "1024x1536": 0.060},  # TODO confirm
    },
}


def _resolve_quality(model, quality):
    """`auto` -> the most expensive tier the model has (conservative estimate)."""
    tiers = PRICING.get(model, {})
    if quality in tiers:
        return quality
    for candidate in ("high", "medium", "low"):
        if candidate in tiers:
            return candidate
    return None


def _resolve_size(row, size):
    """`auto` -> the most expensive size in the row (conservative estimate)."""
    if not row:
        return None
    if size in row:
        return size
    return max(row, key=row.get)


def price_per_image(model, size, quality):
    """USD for one image, or None if the combination is not in the table."""
    tiers = PRICING.get(model)
    if not tiers:
        return None
    q = _resolve_quality(model, quality)
    row = tiers.get(q)
    s = _resolve_size(row, size)
    if row is None or s is None:
        return None
    return row[s]


def estimate_cost(model, size, quality, n):
    """USD estimate for the whole request (price x n), or None if unknown."""
    unit = price_per_image(model, size, quality)
    if unit is None:
        return None
    return round(unit * max(int(n), 0), 4)


def actual_cost(model, size, quality, num_images):
    """Recorded cost = documented per-image price x images actually returned."""
    return estimate_cost(model, size, quality, num_images)


def pricing_json():
    """Plain dict for the front-end live estimator."""
    return PRICING
