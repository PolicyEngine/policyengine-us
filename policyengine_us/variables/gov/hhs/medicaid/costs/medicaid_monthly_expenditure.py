from policyengine_us.model_api import *


class medicaid_monthly_expenditure(Variable):
    value_type = float
    entity = Person
    label = "Monthly Medicaid expenditures for allocating the annual match"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/#v",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=4",
    )
    documentation = "Report the distribution of full-scope service expenditures by month when known. The annual cost remains the total to allocate. With no positive amounts, spread yearly spending evenly across covered months."
