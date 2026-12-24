from policyengine_us.model_api import *


class tn_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant's base-period wages earn a weekly benefit amount and
    meet the tests of Tenn. Code Ann. § 50-7-301(d)(3)(B) and (C) and, when
    those wages include wages paid before an earlier benefit year began,
    whether wages since that year began meet the § 50-7-302(b)(1) test. tn_ui
    says when to mark an earlier year for that test. A claimant who fails any
    of them gets no benefits.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Tennessee Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.TN
    reference = (
        # PDF pages 285, 292
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=285",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2026/TNCodeBill_Volume2_2026.pdf#page=36",
    )

    def formula_2026(person, period, parameters):
        # The eligibility parameters start on the December 1, 2023 date that
        # SA0415 re-enacted § 50-7-301(d); the original enactment date was not
        # located, so the program starts in 2026, like tn_ui.
        p = parameters(period).gov.states.tn.dlwd.unemployment_insurance.eligibility
        wba = person("tn_ui_weekly_benefit_amount", period)
        base_period_wages = person("tn_ui_base_period_wages", period)
        high_quarter_wages = person("tn_ui_high_quarter_wages", period)
        # The benefit table begins at $780.01 average wages across the two
        # highest quarters; no weekly benefit is assigned below that amount.
        qualifies_for_wba = wba > 0
        # Section 50-7-301(d)(3)(B)-(C) sets inclusive wage thresholds.
        meets_base_period_test = base_period_wages >= p.base_period_wba_multiplier * wba
        outside_high_quarter = base_period_wages - high_quarter_wages
        minimum_outside_wages = min_(
            p.outside_high_quarter_wba_multiplier * wba,
            p.outside_high_quarter_wages_cap,
        )
        meets_other_quarters_test = outside_high_quarter >= minimum_outside_wages
        # Section 50-7-302(b)(1): wages since an earlier benefit year began.
        meets_requalifying_test = person("tn_ui_meets_requalifying_test", period)
        return (
            qualifies_for_wba
            & meets_base_period_test
            & meets_other_quarters_test
            & meets_requalifying_test
        )
