from policyengine_us.model_api import *


class ar_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Arkansas Medicaid LTSS state-excluded monthly income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly receipts included within an Arkansas institutional Medicaid "
        "applicant's reported gross unearned income that Arkansas Medical "
        "Services Policy Manual excludes when determining financial "
        "eligibility: (1) cash dividends from participating insurance policies "
        "under MS E-451(6) (Code of AR Rules Part 1333, p. 163; excluded for "
        "eligibility though counted in post-eligibility patient liability), and "
        "(2) qualifying temporary full SSI continuation payments received "
        "during the first three months of institutionalization under MS H-401 "
        "(p. 299). Do not duplicate VA Aid and Attendance/Housebound "
        "(medicaid_ltss_va_aid_and_attendance_income), VA CME/UME "
        "(medicaid_ltss_excluded_non_income), or long-term care insurance "
        "(medicaid_ltss_long_term_care_insurance_income). Defaults to zero."
    )
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=163",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=299",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
