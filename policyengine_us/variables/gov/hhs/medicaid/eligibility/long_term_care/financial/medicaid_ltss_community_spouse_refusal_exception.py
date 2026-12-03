from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_refusal_exception(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS community spouse refusal or support-assignment exception"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags whether an institutionalized applicant with a community spouse "
        "satisfies one of the three federal 42 USC 1396r-5(c)(3) exceptions "
        "to counting community-spouse resources at initial eligibility: "
        "(A) the institutionalized spouse has assigned to the state any "
        "rights to support from the community spouse, (B) the "
        "institutionalized spouse lacks the ability to execute an assignment "
        "due to physical or mental impairment and the state has the right to "
        "bring a support proceeding against a community spouse without such "
        "assignment, or (C) the state determines that denial of eligibility "
        "would work an undue hardship (implemented in Ohio Admin. Code "
        "5160:1-6-04(E)(6), Oregon under 42 USC 1396r-5(c)(3), Ala. Admin. "
        "Code r. 560-X-25-.16(10)-(11), GA DHS Medicaid Policy Manual "
        "§ 2502, 405 IAC 2-3-15, and IDAPA 16.03.05.747). When true at "
        "initial eligibility in Ohio, Oregon, Alabama, Georgia, Indiana, "
        "and Idaho, the applicant is tested on their own countable "
        "resources (or solely owned/titled resources in Ohio when "
        "oh_medicaid_ltss_solely_owned_countable_resources is supplied) "
        "against the individual limit."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-15",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf",
    )
