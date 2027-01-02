from policyengine_us.model_api import *


class military_retirement_pay_is_armed_forces(Variable):
    value_type = bool
    entity = Person
    label = "Own military retirement pay is from the armed forces"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Classifies a person's own military retirement pay, and the disability "
        "retired pay in disability_benefits_from_military_plan. Set it to false "
        "for retired pay from the National Oceanic and Atmospheric "
        "Administration or Public Health Service commissioned corps. One value "
        "covers both, because a person who qualifies for retired pay under more "
        "than one provision is paid under the most favorable one (10 U.S.C. "
        "1401(b)). Use "
        "military_retirement_pay_survivors_is_armed_forces for survivor annuities."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t10/s101/",
        "https://uscode.house.gov/us/usc/t10/s1401/",
    )
