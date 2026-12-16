from policyengine_us.model_api import *


def _poverty_fraction(tax_unit, period, *, round_2014=False):
    magi = max_(0, tax_unit("aca_magi", period))
    guideline = tax_unit("aca_fpg", period).astype(np.float64)
    has_guideline = guideline > 0
    safe_guideline = where(has_guideline, guideline, 1)

    # Compare dollar amounts at the next whole percent. This avoids dropping
    # an exact boundary when the percentage calculation rounds slightly down.
    magi_cents = 100 * magi
    next_percent = np.ceil(magi_cents / safe_guideline)
    boundary_cents = next_percent * safe_guideline
    boundary = boundary_cents / 100
    # A calculated MAGI can still inherit float32 amounts from other income
    # variables. Keep the boundary when that value rounds to its exact cent.
    at_stored_boundary = (magi == boundary.astype(np.float32)) & (
        np.rint(magi_cents) == boundary_cents
    )
    whole_percent = next_percent - ((magi < boundary) & ~at_stored_boundary)

    if round_2014:
        # In the 100%–399% range, ties round up. Compare the half-point
        # threshold in dollars, as with the whole-point threshold above.
        nearest = whole_percent + (magi >= (whole_percent + 0.5) * safe_guideline / 100)
        rounded_up = whole_percent + (magi > whole_percent * safe_guideline / 100)
        whole_percent = np.select(
            [
                (magi >= safe_guideline) & (magi <= 399 * safe_guideline / 100),
                magi > 4 * safe_guideline,
            ],
            [nearest, min_(rounded_up, 999)],
            default=whole_percent,
        )

    # HHS has no poverty guideline for Guam, Puerto Rico or the Virgin Islands.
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
