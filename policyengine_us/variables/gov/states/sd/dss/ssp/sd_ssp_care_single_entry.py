from policyengine_us.model_api import *


class sd_ssp_care_single_entry(Variable):
    value_type = bool
    entity = Person
    label = "Only this spouse entered South Dakota SSP care this month"
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
    )
    documentation = (
        "Set for the spouse who enters nonwaiver assisted living or adult foster "
        "care in a month when the couple lived together before entry and the other "
        "spouse did not enter care. Set it only for the calendar month of entry. "
        "When the entering spouse is modeled in a separate facility household, "
        "both spouses must still belong to the same marital_unit so the model "
        "pools their income and resources in the entry month."
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
