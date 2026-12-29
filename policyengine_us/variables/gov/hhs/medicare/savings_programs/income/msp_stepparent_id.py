from policyengine_us.model_api import *


class msp_stepparent_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "ID of a Medicare Savings Program child's stepparent"
    documentation = (
        "In Maine and Rhode Island, when a child's reported parent links or inferred tax-unit parents "
        "include a stepparent, identify that person here so their income and "
        "living allowance are excluded from the child's monthly budget. A "
        "negative value means no listed stepparent has been identified."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-7-2",
        "https://rules.sos.ri.gov/regulations/part/210-40-05-1",
    )
