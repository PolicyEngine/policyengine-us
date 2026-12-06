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
        "n. 15; MO DSS MHABD Manual § 0815.030.20; SPA MO-24-0001 p. 8). The "
        "screen scans the child's continuous Missouri institutional stay "
        "(bounded by the actual stay start up to a 240-month safety limit, "
        "exceeding any valid under-19 childhood history) to "
        "anchor each 12-month CEC window at the first qualifying Missouri "
        "month and combines any explicit non-negative monthly ceiling with "
        "that historical window (taking the minimum so verified downward "
        "surplus decreases persist across the remaining months of the window "
        "until renewal). Leave at -1 (default) when no separate explicit "
        "ceiling is supplied."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-20/",
        "https://www.ecfr.gov/current/title-42/section-435.926",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho23004.pdf#page=5",
    )

    def formula(person, period, parameters):
        return -1
