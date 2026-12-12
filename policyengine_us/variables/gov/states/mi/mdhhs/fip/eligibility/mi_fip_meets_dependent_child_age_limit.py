from policyengine_us.model_api import *


class mi_fip_meets_dependent_child_age_limit(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Michigan FIP dependent child age and school criteria"
    definition_period = YEAR
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=2"
    )
    defined_for = StateCode.MI

    def formula(person, period, parameters):
        age = person("age", period)
        in_high_school = person("is_in_secondary_school", period)
        return age < where(in_high_school, 19, 18)
