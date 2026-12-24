from policyengine_us.model_api import *


class ky_medicaid_ltss_receives_magi_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky Medicaid LTSS resident receives institutional services through a MAGI Medicaid category"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Kentucky institutional resident is applying for or "
        "receiving Medicaid through a MAGI coverage category (for example, "
        "MAGI pregnancy coverage) rather than an ABD institutional Medicaid "
        "category, even if the resident is also blind or disabled. Under "
        "Kentucky DCBS MS 3300 (p. 252), KY MAGI MS 2000 (p. 54), MS 3540 "
        "(p. 273), and 42 C.F.R. § 435.603(j)(3)-(4), a spouse continuing "
        "in a MAGI category that supports nursing-facility level of care "
        "does not trigger the dual-ABD shared-room couple budget for the "
        "other ABD institutional spouse."
    )
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=252",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVB.pdf#page=54",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-G/section-435.603",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month MAGI flag from carrying into later ABD months.
        return False
