from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_current_month_distributed_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa MAIT current-month trust earnings paid out in the same month"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Current-month interest, dividends, or other trust earnings received "
        "by an Iowa Medical Assistance Income Trust (MAIT) and paid out to "
        "or made available to the beneficiary as countable income during the "
        "same month under Iowa Code § 633C.1(1) and § 633C.3(1)(b)/(2)(b). "
        "Under Iowa Code § 633C.1(12) and § 633C.3, these earnings count "
        "toward the 125% statewide average private-pay nursing-facility "
        "charge MAIT ceiling and as countable eligibility income (distinct "
        "from prior-principal distributions reported in "
        "medicaid_ltss_qit_countable_distributions, retained earnings in "
        "ia_medicaid_ltss_mait_retained_trust_earnings, and direct-to-facility "
        "or medical-provider trust earnings payments in "
        "ia_medicaid_ltss_mait_direct_medical_earnings, which are not income "
        "to the client under Iowa HHS Manual 8-I printed p. 48 items 5-6). "
        "Defaults to 0 each month."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/633C.1.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
    )

    def formula(person, period, parameters):
        return 0
