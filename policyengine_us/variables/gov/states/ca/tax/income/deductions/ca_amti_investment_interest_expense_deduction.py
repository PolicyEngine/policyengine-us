from policyengine_us.model_api import *


class ca_amti_investment_interest_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "California investment interest allowed for AMT"
    unit = USD
    reference = "https://www.ftb.ca.gov/forms/2022/2022-540-p-instructions.html"
    definition_period = YEAR
    defined_for = StateCode.CA
    documentation = """
    Line 8 of the AMT FTB 3526. Defaults to the regular FTB 3526 amount
    when the separately recalculated AMT amount is unavailable.
    """

    adds = ["ca_investment_interest_expense_deduction"]
