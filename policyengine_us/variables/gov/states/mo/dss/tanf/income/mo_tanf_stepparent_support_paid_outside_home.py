from policyengine_us.model_api import *


class mo_tanf_stepparent_support_paid_outside_home(Variable):
    value_type = float
    entity = Person
    label = "Missouri TANF stepparent's support paid outside the home"
    documentation = (
        "Amounts a stepparent actually pays to people living outside the home: "
        "court-ordered child support and alimony, and payments to people they "
        "claim or could claim as federal tax dependents. Child support and "
        "alimony entered in other variables do not reduce deemed income, "
        "because they can go to someone in the home."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/"
    )
    defined_for = StateCode.MO
