from policyengine_us.model_api import *


class savers_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Potential value of the Retirement Savings Credit"
    unit = USD
    reference = (
        "https://www.irs.gov/pub/irs-pdf/f8880.pdf",
        "https://uscode.house.gov/us/usc/t26/s25B/#c",
    )

    adds = ["savers_credit_person"]
