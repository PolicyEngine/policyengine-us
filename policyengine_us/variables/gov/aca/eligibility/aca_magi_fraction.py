from policyengine_us.model_api import *


def _whole_cents(amount):
    return np.rint(100 * amount.astype(np.float64))


def _poverty_fraction(tax_unit, period, *, round_2014=False):
    magi = max_(0, tax_unit("aca_magi", period))
    guideline = tax_unit("aca_fpg", period)
    # HHS defines no guideline for Puerto Rico, Guam or the Virgin
    # Islands, whose placeholder is 0, and no Exchange operates there
    # (26 U.S.C. 36B(c)(2)(A); 42 U.S.C. 18024(d)). Their fraction is
    # infinite rather than 0 / 0 (NaN at $0 of income): the eligibility
    # scale's out-of-range cell is false, and the required contribution
    # percentage is capped out to 0. is_aca_marketplace_enrollee excludes
    # them by state group.
    has_guideline = guideline > 0
    safe_guideline = where(has_guideline, guideline, 1)

    # Both amounts are stored in 32 bits. Compare them in whole cents, so
    # that income exactly on a whole percent reaches it and income one cent
    # below doesn't.
    percent = 100 * _whole_cents(magi) / _whole_cents(safe_guideline)
    # From $131,072 on, neighboring cents can share one 32-bit value. Divide the
    # stored amounts there.
    whole_percent = np.floor(
        where(magi < 131_072, percent, 100 * magi / safe_guideline)
    )

    if round_2014:
        # A half rounds up: the instructions turn 3.565 into 357.
        whole_percent = np.select(
            [(percent >= 100) & (percent <= 399), percent > 400],
            [np.floor(percent + 0.5), min_(np.ceil(percent), 999)],
            default=whole_percent,
        )

    return where(has_guideline, whole_percent / 100, np.inf)


class aca_magi_fraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI as fraction of prior-year FPL"
    documentation = (
        "Household income as a fraction of the prior-year federal poverty "
        "line for the premium tax credit tax family and the state of "
        "residence in the coverage year. In 2014 the percentage follows "
        "the Form 8962 line 5 rounding rules. From 2015 the ratio is "
        "truncated to whole percentage points, including above 400%."
    )
    reference = (
        # PDF page 6: line 5 rounding rules for 2014.
        "https://www.irs.gov/pub/irs-prior/i8962--2014.pdf#page=6",
        # PDF page 8: Worksheet 2 truncation starts in 2015.
        "https://www.irs.gov/pub/irs-prior/i8962--2015.pdf#page=8",
        # PDF pages 8-9: line 4 (prior-year poverty line for the line 1
        # family size and the state of residence) and line 5 Worksheet 2
        # (truncation).
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        # 26 CFR 1.36B-1(h), Federal Register page 30387.
        "https://www.govinfo.gov/content/pkg/FR-2012-05-23/pdf/2012-12421.pdf#page=11",
    )
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        return _poverty_fraction(tax_unit, period)

    def formula_2014(tax_unit, period, parameters):
        return _poverty_fraction(tax_unit, period, round_2014=True)

    formula_2015 = formula
