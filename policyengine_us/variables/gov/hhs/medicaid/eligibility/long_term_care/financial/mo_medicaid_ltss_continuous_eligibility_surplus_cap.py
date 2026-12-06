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
        "(CEC) period under age 19, extending through the last day of the "
        "calendar month in which the child turns 19 (42 U.S.C. § 1396a(e)(12); "
        "42 C.F.R. § 435.926; CMS SHO 25-001 p. 2; MO DSS MHABD Manual "
        "§ 0815.030.20; Approved SPA MO-24-0001 § B.1 p. 8, eff. Jan. 1, 2024). "
        "The screen scans the child's continuous Missouri institutional stay "
        "including pre-2024 enrollment history (bounded by the actual stay "
        "start up to a 240-month safety limit) to anchor each 12-month CEC "
        "window, carrying children enrolled on January 1, 2024 (including "
        "those awaiting Missouri's unwinding renewal via "
        "mo_medicaid_ltss_pre_2024_unwinding_enrolled per MO DSS IM-26 and "
        "CMS SHO 25-001 p. 8) through the remainder of their current 12-month "
        "eligibility period, and combines any explicit non-negative monthly "
        "ceiling with that historical window (taking the minimum so verified "
        "downward surplus decreases persist across the remaining months of "
        "the window until renewal). Leave at -1 (default) when no separate "
        "explicit ceiling is supplied."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-20/",
        "https://www.ecfr.gov/current/title-42/section-435.926",
        "https://www.medicaid.gov/medicaid/spa/downloads/MO-24-0001.pdf#page=8",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=2",
    )

    def formula(person, period, parameters):
        return -1
