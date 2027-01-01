from policyengine_us.model_api import *


def exact_earned_income(spm_unit, period, parameters):
    """Countable earned income in double precision, before it is stored."""
    person = spm_unit.members
    countable = person("snap_countable_earner", period.first_month)
    included = person("is_snap_immigration_status_eligible", period.first_month)
    size = spm_unit("ne_liheap_household_size", period)
    # 475 NAC 3-002.06(A)-(B), incorporated by 476 NAC 2-002.01:
    # prorate excluded members' countable income across all members and
    # retain the eligible members' shares. Eligible members count in full.
    fraction = size / max_(spm_unit("spm_unit_size", period), 1)
    share = where(included, 1, spm_unit.project(fraction))
    # 475 NAC 3-002.04(B)(i), in the text in effect for FY2026 (the current
    # text renumbers it), counts each source of self-employment, so the
    # existing net business and farm inputs are read, each floored at zero,
    # without another business expense deduction. The farm-loss offset needs
    # each farm's loss without depreciation and at least $1,000 of gross
    # proceeds, and an equipment gain needs the business it belongs to. The
    # inputs give neither, so both are left out (issue 13304).
    # Without a usable return, apply the SNAP disregard to receipts
    # for each business reporting costs (475 NAC 3-002.04(B)(i)-(iii)).
    p = parameters(period).gov.states.ne.dhhs.liheap
    without_return = person("ne_liheap_business_without_tax_return", period)
    rate = parameters(period).gov.usda.snap.income.deductions.self_employment.rate.NE
    expenses = {
        "self_employment_income": "self_employment_tax_expenses",
        "sstb_self_employment_income": "sstb_self_employment_tax_expenses",
    }
    # Inputs are stored in single precision. Take each one back to whole cents
    # and add in double precision, so that no share or sum loses a fraction of
    # a cent on the way to an income limit.
    cents = 0
    for source in p.earned_income_sources:
        net = np.rint(person(source, period).astype(np.float64) * 100)
        amount = max_(net, 0)
        if source in expenses:
            costs = person(expenses[source], period).astype(np.float64)
            cost_cents = max_(np.rint(costs * 100), 0)
            receipts = max_(net + cost_cents, 0)
            amount = where(
                without_return & (cost_cents > 0), receipts * (1 - rate), amount
            )
        cents = cents + amount
    # 475 NAC 3-002.02(A)(ii). Managed rent is already net and cannot
    # be Federal Work-Study pay. Only the pupil exclusion applies.
    rent = person("snap_earned_rental_income", period).astype(np.float64)
    pupil = person("snap_excluded_child_earner", period.first_month)
    earned_cents = cents * countable + np.rint(rent * 100) * ~pupil
    return spm_unit.sum(earned_cents * share) / 100


class ne_liheap_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP gross countable earned income"
    defined_for = StateCode.NE
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/NE_Plan_2026.pdf#page=7",
        # 475 NAC 3-002.04(B)(i) (page 44) and 3-002.06 (pages 47-48).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
    )

    def formula(spm_unit, period, parameters):
        return exact_earned_income(spm_unit, period, parameters)
