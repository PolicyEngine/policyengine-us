from policyengine_us.model_api import *


class me_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Maine nursing facility monthly semi-private private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Monthly semi-private room private-pay rate for the Maine nursing "
        "facility where the applicant resides under 10-144 C.M.R. ch. 332, "
        "§§ 14-1.1(II)(A) and 14-5.2 (gross non-excluded income must be "
        "strictly less than this rate). Both Maine nursing-facility pathways "
        "(SPECIAL_INCOME and INSTITUTIONAL_MEDICALLY_NEEDY) fail closed when "
        "this rate is 0 or omitted (there is NO Medicaid-rate fallback). "
        "Prospective institutional spenddown deductions project strictly at "
        "the Medicaid reimbursement rate (medicaid_ltss_cost_of_care) per "
        "42 C.F.R. § 435.831(g)(1); actually or deemed-incurred monthly "
        "facility care charges are entered via "
        "medicaid_ltss_incurred_facility_care_expenses (replacing projected "
        "Medicaid-rate care for that month per 42 C.F.R. § 435.831(i)(2)), "
        "while separate non-facility medical bills use "
        "medicaid_ltss_medically_needy_expenses. "
        "Resets to 0 in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-14-5",
        "https://www.ecfr.gov/current/title-42/section-435.831",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
