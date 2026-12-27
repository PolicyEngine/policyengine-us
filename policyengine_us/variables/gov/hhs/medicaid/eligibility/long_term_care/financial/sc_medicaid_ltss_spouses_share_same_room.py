from policyengine_us.model_api import *


class sc_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Both institutionalized South Carolina spouses share the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a South Carolina marital unit share the "
        "same room in a medical institution. Under 42 CFR § 435.602(a)(2)(iii)-(iv) "
        "and S.C. Code Regs. 126-365(H), states have the option to budget "
        "room-sharing spouses as a couple or as individuals (whichever is more "
        "advantageous); this screen fails closed as UNMODELED when both "
        "spouses share a room or enter concurrently in the same admission "
        "month, whereas post-admission separate-room couples and staggered "
        "admissions are budgeted individually. Defaults to false."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.scstatehouse.gov/query?conid=7768413&key=98732&op=codeofregssearch&perpage=10&searchtext=Regulations&start=30",
    )

    def formula(marital_unit, period, parameters):
        return False
