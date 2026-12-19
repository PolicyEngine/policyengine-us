from policyengine_us.model_api import *


class aca_magi_fraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI as fraction of prior-year FPL"
    documentation = (
        "Household income as a fraction of the prior-year federal poverty "
        "line for the premium tax credit tax family and the state of "
        "residence in the coverage year (Form 8962 line 5), truncated to "
        "whole percentage points as Worksheet 2 instructs. For 2014 the "
        "instructions round instead: to the nearest whole percentage from "
        "1.00 to 3.99, down below 1.00 and between 3.99 and 4.00, up above "
        "4.00, and to 999 above 9.99."
    )
    reference = (
        # PDF pages 8-9: line 4 (prior-year poverty line for the line 1
        # family size and the state of residence) and line 5 Worksheet 2
        # (truncation).
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#h",
        # 2014 line 5 rounding rules.
        "https://www.irs.gov/pub/irs-prior/i8962--2014.pdf#page=6",
    )
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        return _truncated_fraction(tax_unit, period)

    def formula_2014(tax_unit, period, parameters):
        # The 2014 instructions for line 5 round rather than truncate: "Round
        # up or down to the nearest whole percentage. For example, for 1.854,
        # enter the result as 185; for 3.565, enter the result as 357." Below
        # 1.00 they round down, between 3.99 and 4.00 down to 399, above 4.00
        # up ("for 4.004, enter the result as 401"), and above 9.99 to 999.
        percent, has_guideline = _percent(tax_unit, period)
        # Inputs are stored in single precision; this tolerance keeps a
        # half or a whole percentage from moving by one rounding step.
        tolerance = 1e-4
        nearest = np.floor(percent + 0.5 + tolerance)
        rounded = select(
            [
                percent < 100 - tolerance,
                percent < 400 - tolerance,
                percent <= 400 + tolerance,
                percent <= 999 + tolerance,
            ],
            [
                np.floor(percent + tolerance),
                min_(nearest, 399),
                400,
                np.ceil(percent - tolerance),
            ],
            default=999,
        )
        return where(has_guideline, rounded / 100, np.inf)

    def formula_2015(tax_unit, period, parameters):
        return _truncated_fraction(tax_unit, period)


def _percent(tax_unit, period):
    """Household income as a percentage of the guideline, and whether the
    state group has a guideline."""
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
    # Multiply before dividing, so income exactly on a whole percentage
    # (100 x 36,621 / 15,650 = 234) isn't floored one point low by a
    # quotient that isn't exactly representable.
    percent = 100 * magi / where(has_guideline, guideline, 1)
    return percent, has_guideline


def _truncated_fraction(tax_unit, period):
    percent, has_guideline = _percent(tax_unit, period)
    return where(has_guideline, np.floor(percent) / 100, np.inf)
