from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_direct_medical_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa MAIT current-month trust earnings paid directly to facility or medical providers"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Current-month interest, dividends, or other trust earnings received "
        "by an Iowa Medical Assistance Income Trust (MAIT) and paid directly "
        "by the trustee to the nursing facility, other Medicaid-covered "
        "medical providers, or Medicaid as reimbursement under Iowa Code "
        "§ 633C.3(1)(c)-(d) and Iowa HHS Employees' Manual 8-I, printed p. 48 "
        "(items 5-6: 'This payment is not considered income to the client'). "
        "Under Iowa Code § 633C.1(12), these trust earnings count toward the "
        "beneficiary's total monthly income for the strict 125% statewide "
        "average private-pay nursing-facility charge MAIT ceiling in "
        "§ 633C.3(1)-(2), are excluded from eligibility income when the MAIT "
        "satisfies that ceiling, and become countable eligibility income "
        "under § 633C.3(2)(b) if the MAIT fails the ceiling. Defaults to 0 "
        "each month."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/633C.1.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
        "https://hhs.iowa.gov/media/18990/download#page=19",
    )

    def formula(person, period, parameters):
        return 0
