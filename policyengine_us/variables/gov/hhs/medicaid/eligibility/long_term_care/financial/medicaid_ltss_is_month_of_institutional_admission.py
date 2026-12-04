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
        "which institutionalized spouses first cease living together). "
        "Distinguishes the actual month of entry/separation from a delayed "
        "first eligibility determination in a subsequent month under Iowa "
        "441 IAC 75.82(2)(c) and (4)(d), Nevada MAM E-245.2.1, and South "
        "Carolina 42 CFR 435.602 / Reg. 126-365(H). Defaults to false each "
        "month so an entry-month flag never carries forward."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/ACO/rule/441.75.82.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://prod.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-200_MAABD_Budget_Methodology_Nov_24_ADA.pdf#page=17",
    )

    def formula(person, period, parameters):
        return False
