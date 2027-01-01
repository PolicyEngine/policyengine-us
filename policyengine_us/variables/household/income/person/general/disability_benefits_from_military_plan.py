from policyengine_us.model_api import *


class disability_benefits_from_military_plan(Variable):
    value_type = float
    entity = Person
    label = "military disability retired pay in disability benefits"
    unit = USD
    documentation = (
        "The part of disability_benefits that is disability retired pay from the "
        "uniformed services. Include this amount in disability_benefits. If "
        "26 U.S.C. 104(a)(4) excludes part of it from income, enter that part in "
        "tax_exempt_disability_benefits too. Leave out Department of Veterans "
        "Affairs compensation, which goes in veterans_benefits, and any pay "
        "already entered in military_retirement_pay. Defaults to zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    reference = "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=19"
