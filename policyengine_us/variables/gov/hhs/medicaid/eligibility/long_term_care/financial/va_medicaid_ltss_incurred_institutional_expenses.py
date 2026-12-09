from policyengine_us.model_api import *


class va_medicaid_ltss_incurred_institutional_expenses(Variable):
    value_type = float
    entity = Person
    label = "Virginia Medicaid LTSS actually incurred institutional care expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly institutional care charges actually incurred by a Virginia "
        "Medicaid LTSS medically needy applicant (for example, nursing "
        "facility days already incurred during the budget period prior to "
        "remaining projected Medicaid per diem care). Under 12VAC30-110-1080, "
        "Virginia combines actually incurred institutional care expenses with "
        "remaining projected Medicaid per diem care (medicaid_ltss_cost_of_care) "
        "and qualifying prior-period unpaid bills "
        "(va_medicaid_ltss_prior_period_unpaid_medical_bills) against the "
        "spenddown liability when projected institutional expenses alone are "
        "less than the spenddown liability. A monthly formula resets this "
        "input to 0 in unspecified months."
    )
    reference = "https://law.lis.virginia.gov/admincode/title12/agency30/chapter110/section1080/"

    def formula(person, period, parameters):
        return 0
