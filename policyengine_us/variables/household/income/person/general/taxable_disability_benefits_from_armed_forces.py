from policyengine_us.model_api import *


class taxable_disability_benefits_from_armed_forces(Variable):
    value_type = float
    entity = Person
    label = "taxable armed forces disability retired pay in disability benefits"
    unit = USD
    documentation = (
        "The part of taxable_disability_benefits_from_military_plan that comes "
        "from service in the armed forces, for states whose exclusion doesn't "
        "cover the NOAA and Public Health Service commissioned corps. "
        "military_retirement_pay_is_armed_forces tells them apart."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t10/s101/"

    def formula(person, period, parameters):
        armed_forces = person("military_retirement_pay_is_armed_forces", period)
        return (
            person("taxable_disability_benefits_from_military_plan", period)
            * armed_forces
        )
