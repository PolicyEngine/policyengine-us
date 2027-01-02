from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.tanf_non_cash_unit_size import (
    snap_filing_group_size,
)
from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import (
    gross_test_income,
    gross_test_share,
    is_below_gross_limit,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    unless_entered,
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
        # whole-dollar limit that they print. Up to eight people the first test still
        # decides between the exact percentage and a limit rounded up. Above eight
        # the printed limit decides alone: Oregon adds a rounded amount for each more,
        # $947 in 2026, so its limit can be dollars away from the exact percentage.
        p = parameters(period).gov.hhs.tanf.non_cash.income_limit
        state = spm_unit.household("state_code_str", period)
        snap_limit = parameters(period).gov.usda.snap.income.limit
        size = spm_unit("snap_unit_size", period)
        has_ineligible_member = snap_filing_group_size(spm_unit, period) > size
        # Before 2022 Oregon's rule didn't say how an ineligible member counts, so the
        # first test decides alone there.
        needs_less = np.isin(state, p.gross_below_limit_states) & ~has_ineligible_member
        above_table = size > snap_limit.increment_household_size_threshold
        # Since 2022 Oregon compares "countable income without proration" with the limit
        # "for the number in the filing group", which includes the ineligible members.
        # The benefit still counts only a part of their income. Those homes were tested
        # another way before, so only the limit that the rule prints decides for them.
        counts_everybody = has_ineligible_member & np.isin(
            state, p.whole_filing_group_states
        )
        if not np.any(needs_less | counts_everybody):
            return within_limit
        person = spm_unit.members
        share = gross_test_share(person, period)
        if np.any(counts_everybody):
            whole_share = where(
                spm_unit.project(counts_everybody),
                ~person("is_snap_nonhousehold_member", period),
                share,
            )
            whole_income = unless_entered(
                gross_income,
                gross_test_income(spm_unit, period, parameters, share),
                gross_test_income(spm_unit, period, parameters, whole_share),
            )
            gross_income = where(counts_everybody, whole_income, gross_income)
            share = whole_share
        below = is_below_gross_limit(
            spm_unit, period, parameters, gross_income, limit, share
        )
        only_printed_limit = counts_everybody | (needs_less & above_table)
        return where(only_printed_limit, below, within_limit & (below | ~needs_less))
