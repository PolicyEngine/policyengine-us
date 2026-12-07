from policyengine_us.model_api import *


class il_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Illinois LTCF monthly private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Monthly private-pay long-term care facility rate recorded for Illinois "
        "MANG(AABD) reference (89 Ill. Adm. Code § 120.61(d)(3)). Under "
        "controlling federal 42 C.F.R. § 435.831(g)(1), prospective institutional "
        "spenddown projections use the Medicaid reimbursement rate "
        "(medicaid_ltss_cost_of_care), not this private-pay rate; actually or "
        "deemed-incurred monthly facility care charges are entered via "
        "medicaid_ltss_incurred_facility_care_expenses (replacing projected "
        "Medicaid-rate care for that month), while separate non-facility medical "
        "bills use medicaid_ltss_medically_needy_expenses. Resets to 0 in "
        "unspecified months."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.831",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.61",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
