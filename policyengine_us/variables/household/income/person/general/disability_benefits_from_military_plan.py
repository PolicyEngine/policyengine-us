from policyengine_us.model_api import *


class disability_benefits_from_military_plan(Variable):
    value_type = float
    entity = Person
    label = "military disability retired pay in disability benefits"
    unit = USD
    documentation = (
        "The part of disability_benefits that is disability retired pay from the "
        "uniformed services. Include this amount in disability_benefits. Leave "
        "out Department of Veterans Affairs compensation, which goes in "
        "veterans_benefits, and any pay already entered in "
        "military_retirement_pay. Defaults to zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income"
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=19"
