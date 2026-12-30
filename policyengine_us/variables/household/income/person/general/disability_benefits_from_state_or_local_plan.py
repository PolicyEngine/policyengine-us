from policyengine_us.model_api import *


class disability_benefits_from_state_or_local_plan(Variable):
    value_type = float
    entity = Person
    label = "disability benefits from a state or local government plan"
    unit = USD
    documentation = (
        "The part of disability_benefits that a state or local government "
        "employee plan pays. Include this amount in disability_benefits. Some "
        "states exempt only benefits from their own plans. Their rules treat "
        "this amount as paid by the state where the person lives, because "
        "survey data doesn't say which state pays. Defaults to zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income"
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=18"
