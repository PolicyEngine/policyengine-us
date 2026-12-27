from policyengine_us.model_api import *


def undo_storage_rounding(amount):
    """Return the whole cents that a stored, single-precision amount stands for.

    An amount further from a whole cent than storage can move it stays as it is,
    such as a prorated share with a third of a cent.
    """
    exact = amount.astype(np.float64)
    cents = np.rint(exact * 100) / 100
    storage_error = np.spacing(np.abs(amount).astype(np.float32)) / 2
    return where(
        np.abs(exact - cents) <= storage_error.astype(np.float64) * 1.001, cents, exact
    )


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
        # 476 NAC 2-002.01 incorporates SNAP's income treatment, but not
        # SNAP's net-income deductions or student/work eligibility tests.
        p = parameters(period).gov.usda.snap.income.sources
        person = spm_unit.members
        # Gross roomer and boarder receipts do not identify net earnings
        # or where they were reported. Keep reported rent unearned.
        # Add whole cents in double precision, as for earned income.
        shared = max_(add(person, period, p.unearned), 0).astype(np.float64)
        unearned_cents = np.rint(shared * 100)
        # 475 NAC 3-002.02(B) also counts income that the model's shared SNAP
        # list leaves out. Skip a source the shared list already has, so that
        # adding one there cannot count it twice here. A loss in one source
        # does not offset another.
        ne = parameters(period).gov.states.ne.dhhs.liheap
        for source in ne.additional_unearned_income_sources:
            if source not in p.unearned:
                amount = max_(person(source, period), 0).astype(np.float64)
                unearned_cents = unearned_cents + np.rint(amount * 100)
        included = person("is_snap_immigration_status_eligible", period.first_month)
        size = spm_unit("ne_liheap_household_size", period)
        # The same 475 NAC 3-002.06(A)-(B) proration applies to unearned income.
        fraction = size / max_(spm_unit("spm_unit_size", period), 1)
        share = where(included, 1, spm_unit.project(fraction))
        unit_unearned = add(spm_unit, period, p.unearned_spm_unit)
        earned = undo_storage_rounding(spm_unit("ne_liheap_earned_income", period))
        # Annual inputs approximate the agency's anticipated income at the
        # application date. 475 NAC 3-002.08 compares a striker's income before
        # the strike with current income and counts the higher; the inputs do
        # not give the income before the strike, so it is not applied.
        unearned = spm_unit.sum(unearned_cents * share) / 100
        return earned + unearned + max_(unit_unearned, 0)
