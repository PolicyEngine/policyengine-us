from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import (
    is_below_gross_limit,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
)


class meets_tanf_non_cash_gross_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets gross income test for TANF non-cash benefit"
    documentation = "Income eligibility (gross income compared to the state's published standard) for TANF non-cash benefit for SNAP BBCE"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)",
        # Oregon: income "is less than 200 percent of the federal poverty level".
        "https://ch461rules.odhs.oregon.gov/rules/461-135-0505.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        # Use the gross-test income concept so states electing full
        # counting of certain ineligible aliens' income under the gross
        # income test (7 CFR 273.11(c)(3)(i)) apply it to this categorical
        # eligibility screen as well.
        gross_income = spm_unit("snap_gross_test_income", period)
        limit = spm_unit("tanf_non_cash_gross_income_limit", period)
        within_limit = ~exceeds_snap_gross_limit(
            spm_unit, period, parameters, gross_income, limit
        )
        # The limit is the state's own, so 7 USC 2014(c), which lets income equal
        # to a federal limit pass, doesn't apply. Some states need less than the
        # whole-dollar limit that they print. Between the exact percentage and a
        # limit rounded up, the first test still decides. Above eight people it
        # decides alone: Oregon adds a rounded-up amount for each more, $947 in 2026,
        # so the limit that it prints is above the exact percentage.
        p = parameters(period).gov.hhs.tanf.non_cash.income_limit
        state = spm_unit.household("state_code_str", period)
        snap_limit = parameters(period).gov.usda.snap.income.limit
        size = spm_unit("snap_unit_size", period)
        needs_less = np.isin(state, p.gross_below_limit_states) & (
            size <= snap_limit.increment_household_size_threshold
        )
        if not np.any(needs_less):
            return within_limit
        below = is_below_gross_limit(spm_unit, period, parameters, gross_income, limit)
        return within_limit & (below | ~needs_less)
