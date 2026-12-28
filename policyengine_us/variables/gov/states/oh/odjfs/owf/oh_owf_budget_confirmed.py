from policyengine_us.model_api import *


class oh_owf_budget_confirmed(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Ohio OWF budget matches the county budget"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Enter true for a month only if the payment standard and countable "
        "income match the county budget. The family must be the assistance "
        "group, gross income must reflect the county's monthly conversion "
        "dropping paycheck cents under OAC 5101:1-23-20(E), and privately "
        "paid care must be entered."
    )

    def formula(spm_unit, period, parameters):
        # A single month's confirmation must not carry forward.
        return False
