from policyengine_us.model_api import *


class or_tanf_is_legally_emancipated(Variable):
    value_type = bool
    entity = Person
    label = "Legally emancipated for Oregon TANF"
    definition_period = MONTH
    reference = "https://ch461rules.odhs.oregon.gov/rules/461-001-0000.pdf#page=5"
    defined_for = StateCode.OR
