from policyengine_us.model_api import *


class ok_tanf_adult_outside_case(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the Oklahoma TANF assistance unit"
    documentation = (
        "Enter true for an adult known to be outside this case, such as a "
        "grandparent living with the child's parent or a stepparent who "
        "cannot join the case. Leave other people unset so their SSI and "
        "SSP exclusions still apply."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
