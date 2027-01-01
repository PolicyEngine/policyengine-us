from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class ms_ui_maximum_benefit_amount(Variable):
    documentation = """
    Total regular benefits payable in a benefit year under Miss. Code Ann.
    § 71-5-507, which entitles "Any otherwise eligible individual" to the
    lesser of 26 times the weekly benefit amount and one-third of base-period
    wages. Zero unless the claimant meets the wage tests of § 71-5-511(e) and
    (f) (ms_ui_monetarily_eligible).
    """

    value_type = float
    entity = Person
    label = "Mississippi UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        # PDF pages 86, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=86",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/benefit-eligibility-requirements/",
        # § 71-5-511(e) and (f)
        "https://billstatus.ls.state.ms.us/documents/2023/html/SB/2800-2899/SB2810SG.htm",
    )

    def formula(person, period, parameters):
        # § 71-5-507: total regular benefits in a benefit year are the lesser
        # of 26 times the weekly benefit amount and one-third of base-period
        # wages, computed to the next lower dollar for benefit years effective
        # on or after October 1, 1983.
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.mba
        weekly_benefit_amount = person("ms_ui_weekly_benefit_amount", period)
        base_period_wages = max_(
            claim_wages(person)("ms_ui_base_period_wages", period), 0
        )
        weekly_benefit_cap = weekly_benefit_amount * p.wba_multiple
        base_period_wages_cap = base_period_wages / p.base_period_wages_divisor
        return np.floor(min_(weekly_benefit_cap, base_period_wages_cap))
