from policyengine_us.model_api import *


class sc_medicaid_ltss_continuing_averaged_va_aid_and_attendance(Variable):
    value_type = float
    entity = Person
    label = "South Carolina continuing averaged monthly VA Aid & Attendance exclusion"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly averaged VA Aid and Attendance or Housebound amount included "
        "within sc_medicaid_ltss_continuing_averaged_monthly_income for a "
        "continuing South Carolina beneficiary with variable income under "
        "S.C. Code Regs. 126-365(H)(3)-(4) and 20 CFR 416.1103(b)(1). When "
        "sc_medicaid_ltss_continuing_averaged_monthly_income is supplied (>= 0) "
        "in a continuing month, only this averaged exclusion (not raw "
        "current-month medicaid_ltss_va_aid_and_attendance_income) is deducted "
        "from the averaged gross figure."
    )
    reference = (
        "https://www.scstatehouse.gov/query?conid=7768413&key=98732&op=codeofregssearch&perpage=10&searchtext=Regulations&start=30",
        "https://www.ecfr.gov/current/title-20/section-416.1103",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month averaged exclusion from carrying into later months.
        return 0
