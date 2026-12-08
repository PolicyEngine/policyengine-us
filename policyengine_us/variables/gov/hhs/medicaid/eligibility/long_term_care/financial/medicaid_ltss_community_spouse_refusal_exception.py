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
        "Code r. 560-X-25-.16(10)-(11), Georgia and Indiana under 42 USC "
        "1396r-5(c)(3), Idaho under 42 USC 1396r-5(c)(3) and approved "
        "SPA ID-21-0010, page 4, Arizona (A.A.C. R9-28-410(B)(3) and 42 "
        "USC 1396r-5(c)(3)), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(l)1.(i)(II) and .08(5)(n)5.(ii), formerly (k) "
        "and (m), and independent federal support-assignment/incapacity "
        "under 42 USC 1396r-5(c)(3)), New Mexico (42 USC 1396r-5(c)(3)), "
        "South Dakota (42 USC 1396r-5(c)(3)), Alaska (42 USC 1396r-5(c)(3)), "
        "Mississippi (42 USC 1396r-5(c)(3)), Oklahoma (42 USC 1396r-5(c)(3)), "
        "Kentucky (42 USC 1396r-5(c)(3)), Arkansas (42 USC 1396r-5(c)(3)), "
        "Iowa (441 IAC 75.82(4)(a)(4) and 42 USC 1396r-5(c)(3)), Nevada (NV "
        "MAM F-115.2 and 42 USC 1396r-5(c)(3)), and South Carolina (42 USC "
        "1396r-5(c)(3))). In Iowa, Nevada, and South Carolina, "
        "medicaid_ltss_csra_resource_eligible scopes this exception to "
        "explicitly supplied months (omitted months do not carry forward in "
        "the resource screen, even though direct reads of this input variable "
        "reflect PolicyEngine Core's default input carry-forward). When true "
        "at initial eligibility in those states, the protection is additive "
        "under 42 USC 1396r-5(c)(2)-(3): it preserves an ordinary CSRA pass "
        "and also passes an applicant whose own countable resources (or "
        "solely owned/titled resources in Ohio when "
        "oh_medicaid_ltss_solely_owned_countable_resources is supplied) "
        "meet the individual limit."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://www.medicaid.gov/Medicaid/spa/downloads/ID-21-0010.pdf#page=4",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )
