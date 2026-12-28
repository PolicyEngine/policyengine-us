from policyengine_us.model_api import *


class wi_works_expected_to_finish_school(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = YEAR
    label = "Expected to finish secondary school before the Wisconsin Works age limit"
    documentation = (
        "Assume timely completion for enrolled students. Set false for part-time "
        "attendance or if the student will not finish before the age limit."
    )
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141/1"
