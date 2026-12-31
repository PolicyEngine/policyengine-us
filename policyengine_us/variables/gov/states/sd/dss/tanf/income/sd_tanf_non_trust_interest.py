from policyengine_us.model_api import *


class sd_tanf_non_trust_interest(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "South Dakota TANF interest from sources other than a trust"
    documentation = (
        "Enter non-trust interest in the month received. Any amount above "
        "one twelfth of annual interest also exempts interest in other months "
        "of the same year, up to their remaining monthly limits."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html"

    def formula(person, period, parameters):
        # Use zero for a month with no reported amount.
        return 0
