from policyengine_us.model_api import *


class az_medicaid_ltss_pre_sept_30_1989_institutionalization(Variable):
    value_type = bool
    entity = Person
    label = "Arizona Medicaid LTSS continuous institutionalization began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags an Arizona ALTCS institutionalized spouse whose continuous "
        "period of institutionalization began strictly before September 30, "
        "1989. Under 42 U.S.C. § 1396r-5(c)(1)(A), A.A.C. R9-28-410, and "
        "AHCCCS EPM MA508, Arizona excludes pre-September 30, 1989 continuous "
        "stays from the Community Spouse Resource Deduction (CSRD) resource "
        "methodology (receiving $0 CSRA and testing only the applicant's own "
        "resources against the $2,000 individual resource limit) while "
        "retaining MCCA post-eligibility income rules."
    )
    reference = (
        "https://uscode.house.gov/us/usc/119-124/t42/s1396r-5/",
        "https://apps.azsos.gov/public_services/Title_09/9-28.pdf#page=25",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/MA0508.htm",
    )
