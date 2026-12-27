from policyengine_us.model_api import *


class co_tanf_expected_to_finish_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Colorado TANF secondary student expected to finish school before age 19"
    definition_period = YEAR
    defined_for = StateCode.CO
    default_value = True
    documentation = (
        "Defaults to expecting completion before age 19 for full-time secondary "
        "students. The annual input cannot represent a change during the year."
    )
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=6"
