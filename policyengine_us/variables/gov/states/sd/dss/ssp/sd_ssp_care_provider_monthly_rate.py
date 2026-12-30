from policyengine_us.model_api import *


class sd_ssp_care_provider_monthly_rate(Variable):
    value_type = float
    entity = Person
    label = "South Dakota SSP care provider's full monthly rate"
    definition_period = MONTH
    defined_for = StateCode.SD
    unit = USD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:15",
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:10",
    )
    documentation = (
        "Enter the verified full monthly rate for the selected assisted living "
        "or adult foster care provider, even for a partial stay. Also report "
        "the approved charge for the covered days in sd_ssp_approved_care_cost. "
        "Leave zero to use the published or estimated monthly rate."
    )

    def formula(person, period, parameters):
        # A verified rate applies only to the reported month.
        return 0
