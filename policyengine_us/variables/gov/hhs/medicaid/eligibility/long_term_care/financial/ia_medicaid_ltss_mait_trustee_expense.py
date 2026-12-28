from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_trustee_expense(Variable):
    value_type = float
    entity = Person
    label = "Iowa MAIT authorized monthly trustee expense"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Actual monthly reasonable trustee expense paid or set aside from an "
        "Iowa Medical Assistance Income Trust under Iowa Code "
        "§ 633C.3(2)(a). Without court approval, the statutory deduction is "
        "capped at $10 per month when the beneficiary's total monthly income "
        "equals or exceeds 125% of the statewide average monthly private-pay "
        "nursing facility cost (ia_medicaid_ltss_mait_invalid=True). Does not "
        "reduce countable income when no trust receipts exist. Defaults to 0 "
        "each month."
    )
    reference = "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf"

    def formula(person, period, parameters):
        return 0
