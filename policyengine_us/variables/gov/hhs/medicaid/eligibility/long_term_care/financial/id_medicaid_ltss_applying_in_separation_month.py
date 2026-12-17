from policyengine_us.model_api import *


class id_medicaid_ltss_applying_in_separation_month(Variable):
    value_type = bool
    entity = Person
    label = "Idaho non-FSI couple applying in the month of institutional separation"
    definition_period = MONTH
    default_value = True
    documentation = (
        "True when one or both spouses in an Idaho non-FSI married couple "
        "apply for long-term care Medicaid during the calendar month they "
        "separated from their mutual home to enter a long-term care facility "
        "(IDAPA 16.03.05.762). Defaults to true so separation-month mutual "
        "availability fails closed when SSI or AABD cash is received or "
        "approved. Set false for a delayed first application filed in a "
        "subsequent calendar month (where medicaid_ltss_is_initial_eligibility_determination "
        "remains true) or for post-separation continuing months."
    )
    reference = "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56"

    def formula(person, period, parameters):
        return True
