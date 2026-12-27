from policyengine_us.model_api import *


class ok_tanf_adult_outside_case(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the Oklahoma TANF assistance unit"
    documentation = (
        "Enter true for an adult known to be outside this case, such as a "
        "grandparent living with the child's parent or a stepparent who "
        "cannot join the case. This adult's income and resources then count "
        "as zero. Oklahoma counts part of a stepparent's income, so leave a "
        "stepparent with full-time pay unset. Leave a parent excluded for "
        "immigration status unset too, because Oklahoma still counts that "
        "parent's resources. Leave other people unset so their SSI and SSP "
        "exclusions still apply."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-57",
    )
    defined_for = StateCode.OK
