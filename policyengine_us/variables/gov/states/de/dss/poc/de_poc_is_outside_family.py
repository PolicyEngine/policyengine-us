from policyengine_us.model_api import *


class de_poc_is_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Outside the Delaware Purchase of Care family"
    documentation = (
        "Enter true for an adult living with the family who is not a natural, "
        "legal, adoptive or step-parent of any child in the home. Examples "
        "include an adult student, a dependent grandparent, a partner without "
        "a common child or a relative raising the child. If omitted, the "
        "person counts in family income and size."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=20"
