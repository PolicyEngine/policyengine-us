from policyengine_us.model_api import *


class medicaid_ltss_incurred_facility_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS incurred institutional facility care expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Monthly institutional facility care charges actually incurred (or "
        "deemed incurred) by the applicant during the specified month under "
        "42 C.F.R. § 435.831(i)(2) (for example, an incurred month-1 private-pay "
        "nursing-facility bill). Unlike medicaid_ltss_medically_needy_expenses "
        "(which covers separate non-facility medical bills), entering a positive "
        "value here replaces projected Medicaid-rate facility care "
        "(medicaid_ltss_cost_of_care) for that month so the same month's "
        "facility care is never double-counted. Resets to 0 in unspecified months."
    )
    reference = "https://www.ecfr.gov/current/title-42/section-435.831"

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
