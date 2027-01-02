from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.liheap.ne_liheap_earned_income import (
    exact_earned_income,
)


def sum_cents(entity, period, sources):
    """Add income sources in whole cents, in double precision."""
    cents = 0
    for source in sources:
        amount = add(entity, period, [source])
        source_cents = np.rint(np.asarray(amount, dtype=np.float64) * 100)
        if source == "strike_benefits":
            # 475 NAC 3-002.03(A) and 7 CFR 273.9(c)(1) exclude goods.
            # Adjust the source once, whichever list supplies it, before
            # prorating an excluded member's remaining cash income.
            goods = entity("strike_benefits_in_kind", period).astype(np.float64)
            goods_cents = np.rint(goods * 100)
            source_cents -= clip(goods_cents, 0, max_(source_cents, 0))
        cents = cents + source_cents
    return cents


def entered_or_exact(stored, exact):
    """Return the exact amount behind a stored one, or an amount that was entered.

    A stored amount is the exact one rounded to single precision. If the two
    differ by more than that, the amount was entered directly and stands.
    """
    rounding = np.spacing(np.abs(stored).astype(np.float32))
    return where(np.abs(stored - exact) <= rounding, exact, stored)


def countable_earned_income(spm_unit, period, parameters):
    """Countable earned income without storage rounding."""
    return entered_or_exact(
        spm_unit("ne_liheap_earned_income", period).astype(np.float64),
        exact_earned_income(spm_unit, period, parameters),
    )


def countable_gross_income(spm_unit, period, parameters):
    """Gross countable income without storage rounding."""
    return entered_or_exact(
        spm_unit("ne_liheap_gross_income", period).astype(np.float64),
        exact_gross_income(spm_unit, period, parameters),
    )


def exact_gross_income(spm_unit, period, parameters):
    """Gross countable income in double precision, before it is stored."""
    # 476 NAC 2-002.01 incorporates SNAP's income treatment, but not
    # SNAP's net-income deductions or student/work eligibility tests.
    p = parameters(period).gov.usda.snap.income.sources
    person = spm_unit.members
    # Gross roomer and boarder receipts do not identify net earnings
    # or where they were reported. snap_rental_income leaves out the net
    # rent already counted in earnings on the basis of management hours.
    # Whole cents in double precision, source by source, as for earned income.
    unearned_cents = max_(sum_cents(person, period, p.unearned), 0)
    # 475 NAC 3-002.02(B) also counts income that the model's shared SNAP
    # list leaves out. Skip a source the shared list already has, so that
    # adding one there cannot count it twice here. A loss in one source
    # does not offset another.
    ne = parameters(period).gov.states.ne.dhhs.liheap
    for source in ne.additional_unearned_income_sources:
        if source not in p.unearned:
            unearned_cents = unearned_cents + max_(
                sum_cents(person, period, [source]), 0
            )
    included = person("is_snap_immigration_status_eligible", period.first_month)
    size = spm_unit("ne_liheap_household_size", period)
    # The same 475 NAC 3-002.06(A)-(B) proration applies to unearned income.
    fraction = size / max_(spm_unit("spm_unit_size", period), 1)
    share = where(included, 1, spm_unit.project(fraction))
    unit_unearned = sum_cents(spm_unit, period, p.unearned_spm_unit) / 100
    earned = countable_earned_income(spm_unit, period, parameters)
    # Annual inputs approximate the agency's anticipated income at the
    # application date. 475 NAC 3-002.08 compares a striker's income before
    # the strike with current income and counts the higher; the inputs do
    # not give the income before the strike, so it is not applied.
    unearned = spm_unit.sum(unearned_cents * share) / 100
    return earned + unearned + max_(unit_unearned, 0)


class ne_liheap_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP gross countable household income"
    defined_for = StateCode.NE
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/NE_Plan_2026.pdf#page=7",
        # 475 NAC 3-002.06 (pages 47-48).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=47",
        # 475 NAC 3-002.02(B), text in effect from July 28, 2026 (pages 29-30).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=29",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        return exact_gross_income(spm_unit, period, parameters)
