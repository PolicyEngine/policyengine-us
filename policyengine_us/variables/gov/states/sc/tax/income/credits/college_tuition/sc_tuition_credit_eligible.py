from policyengine_us.model_api import *


class sc_tuition_credit_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the South Carolina tuition tax credit"
    definition_period = YEAR
    reference = (
        "https://www.scstatehouse.gov/code/t12c006.php",
        "https://dor.sc.gov/sites/dor/files/forms/I319_2025.pdf#page=1",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        # NOTE: Full-time college enrollment stands in for the 30-credit-hour
        # requirement of S.C. Code § 12-6-3385(B)(3)(b). The other student
        # conditions in § 12-6-3385(B)(3) are assumed to be met.
        return person("is_full_time_college_student", period)
