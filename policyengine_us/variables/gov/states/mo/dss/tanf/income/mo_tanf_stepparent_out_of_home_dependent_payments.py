from policyengine_us.model_api import *


class mo_tanf_stepparent_out_of_home_dependent_payments(Variable):
    value_type = float
    entity = Person
    label = (
        "Missouri TANF stepparent's payments to claimable dependents outside the home"
    )
    documentation = (
        "Monthly payments the stepparent actually makes to nonresidents "
        "they claim or could claim as federal tax dependents. Exclude "
        "amounts already reported as out-of-home court-ordered support."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/"
    )
    defined_for = StateCode.MO
