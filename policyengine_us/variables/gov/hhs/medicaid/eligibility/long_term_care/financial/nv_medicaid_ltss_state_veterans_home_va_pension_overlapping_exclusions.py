from policyengine_us.model_api import *


class nv_medicaid_ltss_state_veterans_home_va_pension_overlapping_exclusions(Variable):
    value_type = float
    entity = Person
    label = (
        "Nevada State Veterans Home VA pension overlap with other federal exclusions"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly dollar portion of "
        "nv_medicaid_ltss_state_veterans_home_va_pension that is already "
        "reported in medicaid_ltss_va_aid_and_attendance_income (VA Aid & "
        "Attendance or Housebound allowance) or "
        "medicaid_ltss_excluded_non_income (e.g., VA continuing/unusual "
        "medical expense reimbursements under 20 CFR § 416.1103(a)(7)). "
        "Defaults to -1 (omitted), which fails closed by treating all "
        "excluded VA Aid & Attendance and federally excluded non-income "
        "receipts as overlapping with the State Veterans Home VA pension so "
        "overlapping dollars are never deducted twice. Set explicitly (for "
        "example, 0 when the resident receives a separate non-overlapping "
        "survivor VA Aid & Attendance award under 38 U.S.C. § 5304 alongside "
        "their own qualifying State Veterans Home VA pension) to preserve "
        "non-overlapping exclusions. A monthly formula resets this input to "
        "-1 in unspecified months."
    )
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-300_Types_of_Earned_and_Unearned_Mar_17.pdf#page=44",
        "https://www.govinfo.gov/link/uscode/38/5304",
    )

    def formula(person, period, parameters):
        return -1
