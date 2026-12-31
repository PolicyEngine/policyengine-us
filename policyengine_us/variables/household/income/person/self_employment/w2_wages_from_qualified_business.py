from policyengine_us.model_api import *


class w2_wages_from_qualified_business(Variable):
    value_type = float
    entity = Person
    label = "W2 wages"
    unit = USD
    documentation = "Share of wages paid by this person to employees as part of a pass-through qualified business or trade."
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#b-4"
