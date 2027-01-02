"""A VA pension based on need, which gets no $20 general exclusion in SSI."""

from policyengine_us.model_api import *


def ssi_need_based_pension(person, period):
    """Each person's own VA pension for the month, or 0.

    20 CFR 416.1124(c)(12) and POMS SI 00830.302 B.1 take no $20 general
    exclusion off a federally funded benefit based on need. Without
    va_pension_income the model treats all of veterans_benefits that SSI
    counts as the pension if receives_veterans_pension is true.

    In a month in which SSI deems income from an ineligible spouse this is
    0, and the month's whole budget stays as it was. The deemed amount
    applies its own $20 exclusion, so both have to change together.
    """
    unearned = max_(person("ssi_unearned_income", period), 0)
    if not np.any(unearned):
        return unearned
    receives = person("receives_veterans_pension", period.this_year)
    amount = person("va_pension_income", period)
    if not np.any(receives | (amount > 0)):
        return np.zeros(person.count, dtype=np.float32)
    remaining = max_(
        person("veterans_benefits", period)
        - max_(person("veterans_benefits_not_income_for_ssi", period), 0),
        0,
    )
    reported = where(amount < 0, where(receives, remaining, 0), amount)
    pension = min_(reported, min_(remaining, unearned))
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period) | (
        person("ssi_income_deemed_from_ineligible_spouse_monthly", period) != 0
    )
    return where(deeming, 0, pension)
