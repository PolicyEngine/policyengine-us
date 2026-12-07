from policyengine_us.model_api import *


class hi_medicaid_ltss_va_housebound_allowance_income(Variable):
    value_type = float
    entity = Person
    label = "Hawaii Medicaid LTSS excluded VA Housebound allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly Veterans Affairs Housebound allowance included within gross "
        "monthly unearned income for a Hawaii Medicaid LTSS applicant. Under "
        "Haw. Code R. § 17-1724.1-39(a)(1)(B) and 20 C.F.R. § 416.1103(b)(1), "
        "VA Housebound allowances are excluded from countable income in Hawaii "
        "(unlike ordinary VA Aid and Attendance allowances, which Hawaii counts "
        "under CMS-approved State Plan Attachment 2.6-A Supplement 4 p. 122; "
        "see conflict us-hi:medicaid-ltss-va-aid-and-attendance-countable)."
    )
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2016/12/HAR-17-1724.1-INCOME-FOR-MAGI-EXCEPTED-Final-10-31-16-1.pdf#page=18",
        "https://medquest.hawaii.gov/api/media/file/Attachment_2_Rev.%2006.2026je06.30.26.pdf#page=122",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
