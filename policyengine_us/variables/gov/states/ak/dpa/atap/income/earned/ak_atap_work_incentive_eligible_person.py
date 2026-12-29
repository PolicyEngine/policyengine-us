from policyengine_us.model_api import *


class ak_atap_work_incentive_eligible_person(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Individual can qualify for the Alaska ATAP work incentive"
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    documentation = (
        "Set to false for a stepparent outside the assistance unit, a "
        "disqualified alien parent or a parent whose income is deemed to "
        "a minor parent under 7 AAC 45.467. Defaults to the model's "
        "qualified immigration status test. If anyone enters this value "
        "for a month, people without an entry for that month are treated "
        "as eligible for the work incentive."
    )

    def formula(person, period, parameters):
        return person("is_citizen_or_legal_immigrant", period.this_year)
