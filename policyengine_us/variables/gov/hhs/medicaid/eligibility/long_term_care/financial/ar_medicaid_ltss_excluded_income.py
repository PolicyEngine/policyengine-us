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
        "applicant's reported gross unearned income that are excluded under "
        "federal SSI statutory rules and Arkansas Medical Services Policy "
        "Manual: qualifying temporary full SSI continuation payments received "
        "during the first three months of institutionalization under 42 U.S.C. "
        "§ 1382(e)(1)(G), 20 CFR 416.212, and MS H-401 (p. 299). Cash "
        "dividends representing a return on capital from participating "
        "life-insurance policies (regardless of policy face value) are "
        "countable unearned income under 42 U.S.C. § 1396b(f)(4)(C), "
        "§ 1382a(a)(2)(F), and 20 CFR 416.1121(c) (without § 1382a(b)(23) "
        "disregards, consistent with approved SPA AR-23-0015 p. 9 through "
        "July 31, 2026 and superseding SPA AR-26-0009 p. 51 effective "
        "August 1, 2026) and must NOT be reported here. By contrast, verified "
        "partial returns or refunds of premiums paid (even when labeled "
        "'dividends' by an insurer, per SSA POMS SI 02310.049) are not income "
        "under federal SSI rules and should be excluded via "
        "medicaid_ltss_excluded_non_income (or omitted from gross unearned income). "
        "Do not duplicate VA Aid and Attendance/Housebound "
        "(medicaid_ltss_va_aid_and_attendance_income), VA CME/UME "
        "(medicaid_ltss_excluded_non_income), or qualifying LTC insurance "
        "medical reimbursements/restricted payments "
        "(medicaid_ltss_long_term_care_insurance_income). Defaults to zero."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396b#f_4_C",
        "https://www.medicaid.gov/sites/default/files/2023-12/AR-23-0015.pdf#page=9",
        "https://www.medicaid.gov/medicaid/spa/downloads/AR-26-0009.pdf#page=51",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=299",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
