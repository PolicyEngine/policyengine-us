from policyengine_us.model_api import *


class inmate_pay(Variable):
    value_type = float
    entity = Person
    label = "Pay for work while an inmate in a penal institution"
    documentation = (
        "Pay already included in earnings for work performed while incarcerated, "
        "including on work release or in a halfway house. The EITC excludes this "
        "amount from earned income."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-2-B-iv",
        "https://www.irs.gov/pub/irs-prior/p596--2021.pdf#page=20",
    )
