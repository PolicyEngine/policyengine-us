from policyengine_us.model_api import *


class acp(Variable):
    value_type = float
    entity = SPMUnit
    label = "Affordable Connectivity Program"
    documentation = "Affordable Connectivity Program amount"
    definition_period = YEAR
    unit = USD
    defined_for = "is_acp_eligible"
    reference = "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title47-section1752&edition=prelim"

    def formula(spm_unit, period, parameters):
        broadband_cost = spm_unit("broadband_cost_after_lifeline", period)
        tribal = spm_unit.household("is_on_tribal_land", period)
        # The program ended on June 1, 2024, so the months of a year can differ.
        amount = parameters.gov.fcc.acp.amount
        max_amount = 0
        for month in period.get_subperiods(MONTH):
            p = amount(month)
            max_amount = max_amount + where(tribal, p.tribal, p.standard)
        return min_(max_amount, broadband_cost)
