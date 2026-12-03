from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_refusal_exception(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS community spouse refusal or support-assignment exception"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags whether an institutionalized applicant with a community spouse "
        "qualifies for the 42 USC 1396r-5(c)(3) exception when the community "
        "spouse refuses to cooperate or make resources available, such as by "
        "assigning support rights to the state Medicaid agency, lacking the "
        "physical or mental ability to execute an assignment, or establishing "
        "undue hardship (for example, Ohio Admin. Code 5160:1-6-04(E)(6) and "
        "Ala. Admin. Code r. 560-X-25-.16(10)-(11)). When true at initial "
        "eligibility in modeled states honoring this flag, the applicant is "
        "tested on their own countable resources against the individual limit "
        "rather than combined spousal resources."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
    )
