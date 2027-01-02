"""A VA pension based on need, which gets no $20 general exclusion in SSI."""

from policyengine_us.model_api import *


def ssi_need_based_pension(person, period):
    """Each person's own VA pension for the month, or 0.

    20 CFR 416.1124(c)(12) and POMS SI 00830.302 B.1 take no $20 general
    exclusion off a federally funded benefit based on need. The amount in
    veterans_benefits is the pension if receives_veterans_pension is true:
    38 U.S.C. 5304(a)(1) pays no compensation beside it for the same service.

    In a month in which SSI deems income from an ineligible spouse this is
    0, and the month's whole budget stays as it was. The deemed amount
    applies its own $20 exclusion, so both have to change together.
    """
    receives = person("receives_veterans_pension", period.this_year)
    if not np.any(receives):
        return np.zeros(person.count, dtype=np.float32)
    pension = min_(
        max_(person("veterans_benefits", period), 0),
        max_(person("ssi_unearned_income", period), 0),
    )
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period) | (
        person("ssi_income_deemed_from_ineligible_spouse_monthly", period) != 0
    )
    return where(receives & ~deeming, pension, 0)
