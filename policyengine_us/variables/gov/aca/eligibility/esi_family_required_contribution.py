from policyengine_us.model_api import *


class esi_family_required_contribution(Variable):
    value_type = float
    entity = Person
    label = "Employee required contribution for family employer coverage"
    documentation = (
        "The portion of the annual premium the employee must pay for coverage "
        "of the employee and every other member of their tax family whom the "
        "plan offers to cover (esi_family_coverage_offered), under the "
        "eligible employer-sponsored plan their own employer offers them "
        "(offered_esi). Enter it on the employee."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(2)"
    )
