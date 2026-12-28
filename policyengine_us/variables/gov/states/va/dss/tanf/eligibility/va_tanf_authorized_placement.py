from policyengine_us.model_api import *


class va_tanf_authorized_placement(Variable):
    value_type = bool
    entity = Person
    label = "Has an authorized Virginia TANF living arrangement"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Use for an approved placement or a known qualifying caretaker the "
        "household and tax unit relationships do not identify. The age and "
        "immigration tests still apply."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/"
    )
