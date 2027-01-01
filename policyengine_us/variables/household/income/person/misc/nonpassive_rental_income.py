from policyengine_us.model_api import *


class nonpassive_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Nonpassive rental real estate income or loss"
    documentation = (
        "The part of rental_income from Schedule E line 26 that is not from "
        "a passive activity under section 469. Enter income as positive and "
        "a loss as negative. This amount is already included in rental_income."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    uprating = "calibration.gov.irs.soi.rental_income_per_capita"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#i-2-E",
        "https://uscode.house.gov/us/usc/t26/s469/#c-7",
        "https://www.irs.gov/pub/irs-prior/p596--2021.pdf#page=7",
    )
