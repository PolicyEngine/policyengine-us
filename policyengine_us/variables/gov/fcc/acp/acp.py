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
        # The discount is monthly (47 U.S.C. 1752(a)(7)(A)) and the costs are
        # yearly, so a twelfth of them counts in each month. In 64 bits, twelve
        # equal months add up to the year's amount to the cent.
        yearly_cost = spm_unit("broadband_cost_after_lifeline", period).astype(float)
        monthly_cost = yearly_cost / MONTHS_IN_YEAR
        tribal = spm_unit.household("is_on_tribal_land", period)
        # The program ended on June 1, 2024, and paid less for May 2024, so the
        # months of a year can differ.
        amount = parameters.gov.fcc.acp.amount
        total = 0
        for month in period.get_subperiods(MONTH):
            p = amount(month)
            max_amount = where(tribal, p.tribal, p.standard)
            total = total + min_(max_amount, monthly_cost)
        return total
