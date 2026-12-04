from policyengine_us.model_api import *


class nv_medicaid_ltss_state_veterans_home_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Nevada qualifying State Veterans Home VA pension"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly qualifying Department of Veterans Affairs pension received "
        "during continuing Medicaid eligibility by an unmarried, childless "
        "Nevada Medicaid beneficiary residing in a qualifying State Veterans "
        "Home (NV MAM E-300, PDF p. 44; post-eligibility treatment at "
        "42 U.S.C. § 1396a(r)(1)(B)(i)). Excluded from countable unearned "
        "income for qualifying continuing unmarried residents in Nevada, net "
        "of overlapping VA Aid & Attendance or federally excluded non-income "
        "(such as VA unreimbursed medical expense reimbursements); defaults "
        "fail closed by treating all excluded VA Aid & Attendance and "
        "medicaid_ltss_excluded_non_income as overlapping unless overridden "
        "via nv_medicaid_ltss_state_veterans_home_va_pension_overlapping_exclusions "
        "(e.g., 0 for separate survivor Aid & Attendance under 38 U.S.C. § 5304). "
        "A monthly formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-300_Types_of_Earned_and_Unearned_Mar_17.pdf#page=44",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm",
    )

    def formula(person, period, parameters):
        return 0
