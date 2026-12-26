from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    exceeds_snap_gross_limit,
    exceeds_snap_limit,
    snap_monthly_income_standard,
)


class meets_tanf_non_cash_net_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets net income test for TANF non-cash benefit"
    documentation = "Income eligibility (net income as a percent of the poverty line) for TANF non-cash benefit for SNAP BBCE"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.2#j_2",
        "https://www.law.cornell.edu/cfr/text/7/273.9#a_3_ii",
        # PDF pages 29-31.
        "https://apps.dhr.alabama.gov/POE/chapters/Chapter%202.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        # Determine if the net income limit applies to the household.
        limits = parameters(period).gov.hhs.tanf.non_cash.income_limit
        applies = limits.net_applies
        state = spm_unit.household("state_code_str", period)
        # Varies depending on if the household has elderly and disabled people.
        hheod = spm_unit("is_tanf_non_cash_hheod", period)
        # Alabama sets a net condition only on the higher gross limit for
        # households whose members are all elderly or disabled, so those at
        # or below its general gross limit face no net test. The line uses
        # the same unrounded product of rate and guideline as the gross test.
        gross_income = spm_unit("snap_gross_test_income", period)
        fpg = spm_unit("tanf_non_cash_fpg", period)
        within_general_gross_limit = ~exceeds_snap_gross_limit(
            spm_unit, period, parameters, gross_income, limits.gross[state] * fpg
        )
        al_split = (state == "AL") & limits.al.net_test_only_above_gross_limit
        hheod_applies = applies.hheod[state].astype(bool) & ~(
            al_split & within_general_gross_limit
        )
        net_limit_applies = where(
            hheod, hheod_applies, applies.non_hheod[state].astype(bool)
        )
        net_income = spm_unit("snap_net_test_income", period)
        net_limit = parameters(period).gov.usda.snap.income.limit.net
        # The state's BBCE net test uses the federal SNAP net standard: the
        # FNS table built per 7 CFR 273.9(a)(3)(ii), including the separately
        # rounded-up increment above eight persons. It is compared against
        # net income in dollars, as the net income test counts it; a raw
        # ratio would deny households exactly at the published standard.
        limit = snap_monthly_income_standard(spm_unit, period, parameters, net_limit)
        # Either the net limit doesn't apply or they pass it.
        return ~net_limit_applies | ~exceeds_snap_limit(net_income, limit)
