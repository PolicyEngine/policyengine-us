from policyengine_us.model_api import *


class ky_medicaid_ltss_temporary_ssi_and_supplements(Variable):
    value_type = float
    entity = Person
    label = "Kentucky qualifying temporary institutional SSI and state supplements"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly temporary institutional SSI payments (42 USC 1382(e)(1)(G)) "
        "and mandatory/optional state supplementation payments excluded from "
        "Kentucky institutional Medicaid countable income under 907 KAR "
        "20:035 section 3(7), which expressly governs aged, blind, or "
        "disabled individuals residing in a nursing facility or other "
        "qualifying medical institution who do NOT have a community "
        "spouse (VA Aid and Attendance and UME under section 3(9) are "
        "reported separately in medicaid_ltss_va_aid_and_attendance_income "
        "and medicaid_ltss_excluded_non_income). Defaults to 0 each month."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/titles/907/020/035/"

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
