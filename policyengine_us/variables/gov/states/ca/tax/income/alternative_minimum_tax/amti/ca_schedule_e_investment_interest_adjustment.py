from policyengine_us.model_api import *


class ca_schedule_e_investment_interest_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "California AMT investment interest adjustment from federal Schedule E"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    documentation = (
        "For a standard-deduction filer with investment interest expense on "
        "federal Schedule E, enter the signed investment interest adjustment "
        "from California Schedule P (540), Part I, line 7."
    )
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-p-instructions.html"
