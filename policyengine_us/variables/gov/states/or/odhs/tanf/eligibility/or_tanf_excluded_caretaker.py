from policyengine_us.model_api import *


class or_tanf_excluded_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Excluded nonparent caretaker for Oregon TANF"
    definition_period = MONTH
    documentation = (
        "Set for a nonparent caretaker relative who chooses to stay out of "
        "the child's need group and meets the non-needy income condition "
        "for exclusion from the financial group under OAR 461-110-0530."
    )
    reference = "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=3"
