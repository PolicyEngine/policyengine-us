from policyengine_us.model_api import *


class mo_tanf_stepparent_dependent_count(Variable):
    value_type = int
    entity = Person
    label = "Missouri TANF stepparent's reported count of claimable dependents"
    documentation = (
        "Number of co-residents the stepparent claims or could claim as "
        "federal tax dependents whose needs are outside the receiving "
        "assistance case. Supply the entire count, including when it is "
        "zero. The default of -1 uses tax-unit membership and parent "
        "links to estimate the count."
    )
    default_value = -1
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/"
    )
    defined_for = StateCode.MO
