from policyengine_us.model_api import *


class disability_benefits_from_state_or_local_plan(Variable):
    value_type = float
    entity = Person
    label = "disability benefits from a state or local government plan"
    unit = USD
    documentation = (
        "The part of disability_benefits that a state or local government "
        "employee plan pays as disability retirement, in any state. Include "
        "this amount in disability_benefits. Leave out temporary disability "
        "pay from a job the person still holds: enter that in "
        "disability_benefits alone. Before minimum retirement age, enter a disability "
        "pension here and not in a pension input, and put the taxable part in "
        "disability_benefits_before_minimum_retirement_age too. Then it counts "
        "as earned income. Leave out a pension that is already in a pension "
        "input, such as taxable_public_pension_income. Defaults to zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=18"
