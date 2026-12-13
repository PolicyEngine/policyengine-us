from policyengine_us.model_api import *


class nv_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Both institutionalized Nevada spouses share the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a Nevada marital unit share the same room "
        "in a medical institution. Under 42 CFR § 435.602(a)(2)(iii)-(iv) and "
        "Nevada MAM E-245.2.1 (p. 17), spouses sharing a room may be budgeted "
        "as a couple (unmodeled here), whereas after the admission month "
        "spouses in separate rooms—even in the same facility—are budgeted "
        "individually. Defaults to false."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-200_MAABD_Budget_Methodology_Nov_24_ADA.pdf#page=17",
    )

    def formula(marital_unit, period, parameters):
        return False
