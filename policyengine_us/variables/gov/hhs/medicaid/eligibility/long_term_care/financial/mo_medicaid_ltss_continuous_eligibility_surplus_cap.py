from policyengine_us.model_api import *


class mo_medicaid_ltss_continuous_eligibility_surplus_cap(Variable):
    value_type = float
    entity = Person
    label = "Missouri Medicaid LTSS continuous-eligibility child vendor-surplus ceiling"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly ceiling recording an already-established vendor "
        "surplus during a child's 12-month Continuous Eligibility for Children "
        "(CEC) period under age 19 (42 C.F.R. § 435.926; CMS SHO 23-004 p. 5 "
        "n. 15; MO DSS MHABD Manual § 0815.030.20). When -1 (default), the "
        "screen automatically looks back across earlier eligible months within "
        "the child's continuous institutional stay (up to 11 prior months) and "
        "prevents an income increase from raising the child's vendor surplus "
        "above the lowest prior eligible surplus in that continuous period."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-20/",
        "https://www.ecfr.gov/current/title-42/section-435.926",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho23004.pdf#page=5",
    )

    def formula(person, period, parameters):
        return -1
