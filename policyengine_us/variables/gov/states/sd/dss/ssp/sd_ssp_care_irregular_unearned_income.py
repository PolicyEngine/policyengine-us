from policyengine_us.model_api import *


class sd_ssp_care_irregular_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "South Dakota SSP care irregular unearned income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:02",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:03",
    )
    documentation = (
        "The portion of this month's gross non-SSI unearned income from all "
        "sources that pay no more than once each calendar quarter. Include "
        "it in the reported gross unearned amount for the same month."
    )

    def formula(person, period, parameters):
        # A single receipt does not recur in the following month.
        return 0
