from policyengine_us.model_api import *


class veterans_benefits_not_income_for_ssi(Variable):
    value_type = float
    entity = Person
    label = "VA medical payments and care allowances excluded from SSI income"
    unit = USD
    definition_period = YEAR
    default_value = 0
    uprating = "gov.ssa.uprating"
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0500830302",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830308",
    )
    documentation = (
        "Keep the full VA payment in veterans_benefits. Enter VA payments for "
        "unreimbursed medical expenses, Aid and Attendance and housebound "
        "allowances here. Do not include these amounts in va_pension_income. "
        "The rest after both parts is compensation for the person's own service. "
        "Do not re-enter money reported in medicaid_ltss_va_aid_and_attendance_income."
    )
