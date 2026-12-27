from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_court_authorized_trustee_expense(Variable):
    value_type = float
    entity = Person
    label = "Iowa court-authorized monthly MAIT trustee expense"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Court-authorized monthly trustee administrative expense for an Iowa "
        "Medical Assistance Income Trust (MAIT) exceeding the standard $10 "
        "monthly cap under Iowa Code § 633C.3(2)(a). When an above-ceiling "
        "MAIT is invalid (gross income >= 125% of statewide average NF rate), "
        "Iowa reduces countable trust receipts by up to $10/month without "
        "court approval (ia_medicaid_ltss_mait_trustee_expense) or the higher "
        "court-authorized monthly expense reported here, capped at current "
        "monthly trust receipts. A monthly formula resets this input to 0 in "
        "months where it is not explicitly supplied."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
        "https://hhs.iowa.gov/media/18990/download#page=20",
    )

    def formula(person, period, parameters):
        return 0
