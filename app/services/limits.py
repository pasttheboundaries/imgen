"""
Pre-generation enforcement (service-wide, protects the API key).

Order: blocked -> model whitelist -> daily image limit (unit = images = sum of n).
Returns a Polish error message to show the user, or None when generation may proceed.
Failed/rejected generations are NOT counted (caller only records on success).
"""

from ..models import ServiceSettings, images_generated_today


def check_can_generate(model, n):
    settings = ServiceSettings.get()

    if settings.blocked:
        return "Serwis jest tymczasowo zablokowany przez administratora."

    if model not in settings.allowed_models_list:
        return f"Model '{model}' nie jest dozwolony. Dozwolone: {', '.join(settings.allowed_models_list)}."

    used = images_generated_today()
    if used + int(n) > settings.daily_limit:
        remaining = max(settings.daily_limit - used, 0)
        return (
            f"Przekroczono dzienny limit serwisu "
            f"(zużyto {used}/{settings.daily_limit}, pozostało {remaining}, żądano {n})."
        )

    return None
