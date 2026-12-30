from policyengine_us.model_api import *


class disability_benefits_from_state_or_local_plan(Variable):
    value_type = float
    entity = Person
    label = "disability benefits from a state or local government plan"
    unit = USD
    documentation = (
        "The part of disability_benefits that a state or local government "
        "employee plan pays, in any state. Include this amount in "
        "disability_benefits. Before minimum retirement age, the taxable part of "
        "a disability pension also goes in "
        "disability_benefits_before_minimum_retirement_age. Leave out a pension "
        "that is already in a pension input, such as "
        "taxable_public_pension_income. Defaults to zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income"
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=18"
