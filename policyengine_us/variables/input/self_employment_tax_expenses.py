from policyengine_us.model_api import *


class self_employment_tax_expenses(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Business costs already deducted from non-SSTB self-employment profit"
    documentation = (
        "Enter only costs subtracted to arrive at this person's non-SSTB "
        "profit or loss. SNAP adds these back to estimate gross receipts. "
        "Report SNAP-allowable expenses separately for the household."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)"
