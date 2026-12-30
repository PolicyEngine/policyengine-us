from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.csr._income import (
    entries_make_up_income,
    household_income,
)


def _whole_cents(amount):
    return np.rint(100 * amount.astype(np.float64))


def _percent(tax_unit, period, parameters):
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

    # A single entry below $131,072 identifies its cent. At and above
    # that amount adjacent cents can coincide, so divide the stored
    # value directly in double precision when the cent is ambiguous.
    guideline_cents = _whole_cents(safe_guideline)
    percent = where(
        magi < 131_072,
        100 * _whole_cents(magi) / guideline_cents,
        100 * magi.astype(np.float64) / safe_guideline,
    )
    if not has_input_for_period(
        tax_unit.simulation, "aca_magi", period
    ) and entries_make_up_income(tax_unit, period, parameters):
        # Addition can lose a cent even below $131,072. Separate entries
        # can also establish a larger total exactly. Use their sum only
        # on returns where both bounds give the same nonnegative cent.
        low, high = [
            _whole_cents(max_(0, household_income(tax_unit, period, parameters, side)))
            for side in (-1, 1)
        ]
        # The entries on this return leave out the income that dependents
        # listed in other tax units bring to aca_magi.
        brought = tax_unit("aca_magi_of_dependents_in_other_tax_units", period)
        percent = where(
            (low == high) & (brought == 0), 100 * low / guideline_cents, percent
        )
    return percent, has_guideline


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
        # 2014, the credit's first year. The 2014 instructions for line 5
        # round rather than truncate: "Round up or down to the nearest whole
        # percentage. For example, for 1.854, enter the result as 185; for
        # 3.565, enter the result as 357." Below 1.00 they round down,
        # between 3.99 and 4.00 down to 399, above 4.00 up ("for 4.004, enter
        # the result as 401"), and above 9.99 to 999.
        percent, has_guideline = _percent(tax_unit, period, parameters)
        rounded = select(
            [
                percent < 100,
                percent < 400,
                percent == 400,
                percent <= 999,
            ],
            [
                np.floor(percent),
                min_(np.floor(percent + 0.5), 399),
                400,
                np.ceil(percent),
            ],
            default=999,
        )
        return where(has_guideline, rounded / 100, np.inf)

    def formula_2015(tax_unit, period, parameters):
        # From 2015 the instructions truncate: "do not round".
        percent, has_guideline = _percent(tax_unit, period, parameters)
        return where(has_guideline, np.floor(percent) / 100, np.inf)
