from policyengine_us.model_api import *


class me_msp_stepparent_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.ME
    label = "ID of a Maine Medicare Savings Program child's stepparent"
    documentation = (
        "When a child's reported parent links or inferred tax-unit parents "
        "include a stepparent, identify that person here so their income and "
        "living allowance are excluded from the child's monthly budget. A "
        "negative value means no listed stepparent has been identified."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-7-2"
    )
