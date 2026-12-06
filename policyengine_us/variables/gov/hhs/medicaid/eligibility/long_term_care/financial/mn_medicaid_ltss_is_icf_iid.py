from policyengine_us.model_api import *


class mn_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Medicaid LTSS resident is in an ICF/IID"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when the Minnesota institutional Medicaid LTSS applicant resides "
        "in an Intermediate Care Facility for Persons with Developmental "
        "Disabilities (ICF/IID) rather than a Medicaid nursing facility, so "
        "the federal 38 U.S.C. § 5503(d) $90 nursing-facility VA pension cap "
        "does not apply and Minn. Stat. § 256B.0575 subd. 1(a)(1) allows "
        "retaining the greater improved veterans pension allowance."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
        "https://uscode.house.gov/us/usc/t38/s5503/",
    )
