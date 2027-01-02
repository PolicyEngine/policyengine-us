from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class ms_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the base-period wage tests of Miss. Code Ann.
    § 71-5-511(e) and, if paid benefits in an earlier benefit year, the
    § 71-5-511(f) test for a later one (ms_ui_meets_requalifying_test).
    Computed only for Mississippi residents: the model treats residence as the
    liable state, and liable-state (interstate) claims are not modeled (see
    ms_ui).
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Mississippi Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MS
    reference = (
        # PDF pages 84, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=84",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/benefit-eligibility-requirements/",
        # § 71-5-511(e) and (f)
        "https://billstatus.ls.state.ms.us/documents/2023/html/SB/2800-2899/SB2810SG.htm",
    )

    def formula(person, period, parameters):
        # § 71-5-511(e), for benefit years beginning after July 1, 1982: base
        # period wages of at least 40 times the weekly benefit amount, wages in
        # at least two base-period quarters, and high-quarter wages of at least
        # 26 times the minimum weekly benefit amount ($780 with the $30
        # minimum). ms_ui_meets_requalifying_test applies § 71-5-511(f).
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance
        high_quarter_wages = claim_wages(person)("ms_ui_high_quarter_wages", period)
        base_period_wages = claim_wages(person)("ms_ui_base_period_wages", period)
        quarters_with_wages = person("ms_ui_quarters_with_wages", period)
        weekly_benefit_amount = person("ms_ui_weekly_benefit_amount", period)
        meets_quarters_test = (
            quarters_with_wages >= p.eligibility.min_quarters_with_wages
        )
        meets_high_quarter_test = (
            high_quarter_wages
            >= p.eligibility.high_quarter_min_wba_multiple * p.wba.min_amount
        )
        meets_base_period_test = (
            base_period_wages
            >= p.eligibility.base_period_wages_wba_multiple * weekly_benefit_amount
        )
        return (
            meets_quarters_test
            & meets_high_quarter_test
            & meets_base_period_test
            & person("ms_ui_meets_requalifying_test", period)
        )
