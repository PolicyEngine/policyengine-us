from policyengine_us.model_api import *


class ia_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Both institutionalized Iowa spouses reside in the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in an Iowa marital unit reside in the same "
        "room in a medical institution. Under approved Iowa Medicaid State "
        "Plan Amendment IA-25-0031 section C.1.a.i.(1) (eff. Jan. 1, 2026), "
        "the state evaluates spouses who are age 65+ or blind/disabled and "
        "share the same room in a Medicaid institution either as living "
        "together or as living separately, whichever is more advantageous to "
        "the couple, from the outset without a six-month waiting period "
        "(superseding the six-month mandatory couple-budget rule in 441 IAC "
        "75.82(2)(b) and 75.82(4)(c); see conflict "
        "us-ia:medicaid-ltss-same-room-couple-budgeting). Because this "
        "individual-budget screen does not model that joint-vs-separate "
        "election, same-room couples fail closed as UNMODELED. Spouses "
        "living in separate rooms—even within the same facility—are budgeted "
        "individually beginning the month after they cease living together "
        "under 441 IAC 75.82(2)(c) and 75.82(4)(d). Defaults to false."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/IA-25-0031.pdf#page=8",
        "https://www.legis.iowa.gov/docs/ACO/rule/441.75.82.pdf",
    )

    def formula(marital_unit, period, parameters):
        return False
