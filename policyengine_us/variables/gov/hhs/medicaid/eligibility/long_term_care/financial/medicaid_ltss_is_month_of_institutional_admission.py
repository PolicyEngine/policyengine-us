from policyengine_us.model_api import *


class medicaid_ltss_is_month_of_institutional_admission(Variable):
    value_type = bool
    entity = Person
    label = "Person is in their calendar month of institutional admission"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True in the calendar month in which the applicant physically enters "
        "an institutional long-term care facility from the community (or in "
        "which institutionalized spouses first cease living together). Used "
        "with Georgia dual-institutional couples (PAMMS §§ 2502, 2503, and "
        "2510, whether in the same or separate facilities), alongside "
        "medicaid_ltss_has_deemable_parent_in_admission_month for Georgia "
        "(PAMMS § 2502) and Indiana (Medicaid PM § 2635.10.00, pp. 66-67) "
        "unmarried minors with a qualifying co-resident ineligible parent, "
        "and under Iowa 441 IAC 75.82(2)(c) and (4)(d), Nevada MAM "
        "E-245.2.1, and South Carolina 42 CFR 435.602 / Reg. 126-365(H) to "
        "distinguish the actual month of entry/separation from a delayed "
        "first eligibility determination in a subsequent month. Defaults to "
        "false each month so an admission-month flag does not carry forward "
        "into post-admission months."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://www.in.gov/dA/ec2cb4f552/Medicaid_PM_2600.pdf?language_id=1#page=66",
        "https://www.legis.iowa.gov/docs/ACO/rule/441.75.82.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://prod.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-200_MAABD_Budget_Methodology_Nov_24_ADA.pdf#page=17",
    )

    def formula(person, period, parameters):
        return False
