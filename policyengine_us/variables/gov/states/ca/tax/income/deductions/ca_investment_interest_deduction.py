from policyengine_us.model_api import *


class ca_investment_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "California AMT investment interest expense adjustment"
    unit = USD
    reference = "https://www.ftb.ca.gov/forms/2022/2022-540-p-instructions.html"
    definition_period = YEAR
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        regular = tax_unit("ca_investment_interest_expense_deduction", period)
        amt = tax_unit("ca_amti_investment_interest_expense_deduction", period)
        return regular - amt
