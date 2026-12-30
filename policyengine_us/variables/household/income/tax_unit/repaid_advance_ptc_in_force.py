from policyengine_us.model_api import *


class repaid_advance_ptc_in_force(Variable):
    value_type = float
    entity = TaxUnit
    label = "repaid advance premium tax credit counted in household net income"
    documentation = (
        "The excess advance premium tax credit payments that the tax unit "
        "received during the year and repays on its federal return. "
        "premium_tax_credit_in_force counts only the credit allowed, and the "
        "federal income tax includes the repayment, so household net income "
        "counts the receipt here and the two cancel. CBO household federal "
        "taxes subtract it for the same reason. Like the credit, it is zero "
        "in a year the federal income tax is abolished."
    )
    definition_period = YEAR
    unit = USD
    reference = "https://www.law.cornell.edu/uscode/text/26/36B#f_2"
    defined_for = "federal_income_tax_in_force"
    adds = ["excess_advance_ptc_repayment"]
