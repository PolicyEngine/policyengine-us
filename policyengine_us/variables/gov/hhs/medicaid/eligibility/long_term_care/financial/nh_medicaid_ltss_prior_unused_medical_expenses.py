from policyengine_us.model_api import *


class nh_medicaid_ltss_prior_unused_medical_expenses(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire Medicaid LTSS prior unused medical debts"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped obligated unpaid prior medical debts that have not been "
        "used to offset a prior spenddown under N.H. Code Admin. R. He-W "
        "878.01(a)(3), (e)(1), and (f). A monthly formula resets this input "
        "to 0 in any month where it is not explicitly supplied so credited "
        "medical debts are never reused across spenddown periods."
    )
    reference = "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-878.01"

    def formula(person, period, parameters):
        return 0
