from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ny_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the N.Y. Labor Law § 527(1)(d) remuneration tests
    and, for a claimant with an earlier claim, the § 527(6) work requirement
    (ny_ui_meets_requalifying_test). The § 527(1)(d) tests are remuneration in
    at least two base-period quarters, high-quarter remuneration of at least
    221 times the minimum wage rounded down to the nearest $100, and
    base-period remuneration of at least one and one-half times high-quarter
    remuneration. Section 527 caps the high-quarter remuneration "used in
    determining a valid original claim" at 22 times the maximum benefit rate,
    so remuneration above the cap leaves both sides of the
    one-and-one-half-times test: a claimant whose high quarter reaches the cap
    needs other-quarter remuneration of half the cap. NYSDOL's benefit rate
    calculator applies the same exception. The cap reads the maximum benefit
    rate in force on January 1 of the simulated year.
    """

    value_type = bool
    entity = Person
    label = "New York UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/527",
        "https://dol.ny.gov/services/ui/pfg/mdl/calculation",
        "https://ux.labor.ny.gov/benefit-rate-calculator/assets/js/benefit-rate-calculator.js",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance
        # Whole cents, so the one-and-one-half-times test is exact at the line.
        high = whole_cents(person("ny_ui_high_quarter_wages", period))
        base = whole_cents(person("ny_ui_base_period_wages", period))
        quarters = person("ny_ui_quarters_with_wages", period)
        # Section 527 caps the high quarter used for the 1.5-times test at
        # 22 times the maximum benefit rate.
        high_cap = np.round(
            p.eligibility.high_quarter_cap_multiple * p.wba.max_amount * 100
        )
        tested_high = min_(high, high_cap)
        # Remuneration above the cap is not counted in either side: this is
        # equivalent to requiring other-quarter remuneration of half the cap.
        tested_base = base - max_(high - high_cap, 0)
        return (
            np.isfinite(high)
            & np.isfinite(base)
            & (quarters >= p.eligibility.min_quarters)
            & (high >= whole_cents(p.eligibility.high_quarter_minimum))
            & (tested_base >= p.eligibility.base_period_multiple * tested_high)
            & person("ny_ui_meets_requalifying_test", period)
        )
