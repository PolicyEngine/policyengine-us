from policyengine_us.model_api import *


class nd_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "North Dakota Medicaid LTSS ICF-ID resident"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the North Dakota institutional resident resides in an "
        "Intermediate Care Facility for Individuals with Intellectual "
        "Disabilities (ICF-ID), receiving the higher ICF-ID monthly personal "
        "needs income level ($149 prior; $153 effective July 1, 2026) instead "
        "of the nursing-care level ($115 prior; $118 effective July 1, 2026) "
        "under N.D. Admin. Code § 75-02-02.1-40(1)(b)(2) and ND HHS Manual "
        "510-05-85-40. Resets to False in unspecified months."
    )
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf",
        "https://www.nd.gov/dhs/policymanuals/51005/Content/510_05_85_40.htm",
    )

    def formula(person, period, parameters):
        return False
