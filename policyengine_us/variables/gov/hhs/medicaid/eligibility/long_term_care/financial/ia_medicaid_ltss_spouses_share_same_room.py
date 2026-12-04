from policyengine_us.model_api import *


class ia_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Both institutionalized Iowa spouses reside in the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in an Iowa marital unit reside in the same "
        "room in a medical institution. Under 441 IAC 75.82(2)(b) and "
        "75.82(4)(c), spouses residing in the same room are budgeted as a "
        "couple for the first six continuous calendar months (unmodeled here), "
        "whereas spouses living in separate rooms—even within the same "
        "facility—are budgeted individually beginning the month after they "
        "cease living together under 441 IAC 75.82(2)(c) and 75.82(4)(d). "
        "Defaults to false."
    )
    reference = "https://www.legis.iowa.gov/docs/ACO/rule/441.75.82.pdf"

    def formula(marital_unit, period, parameters):
        return False
