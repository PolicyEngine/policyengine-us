from policyengine_us.model_api import *


class ca_wdp_eligible_monthly(Variable):
    entity = Person
    value_type = bool
    label = "Eligible for California’s Working Disabled Program in this month"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/california/22-CCR-50193",
        "https://www.law.cornell.edu/regulations/california/22-CCR-50197",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
    )
    documentation = (
        "An entered annual determination covers all months unless a monthly "
        "determination is supplied. Otherwise the monthly income tests use "
        "the same SSI pay history as the annual California worksheets."
    )

    def formula(person, period, parameters):
        year = period.this_year
        if has_input_for_period(person.simulation, "ca_wdp_eligible", year):
            return person("ca_wdp_eligible", year)
        disabled = person("ca_wdp_disability_eligible", year)
        if not disabled.any():
            return False
        months = person("ca_wdp_covered_months_mask", year)
        passes = (months & (1 << (period.start.month - 1))) != 0
        return (
            disabled
            & passes
            & person("ca_wdp_immigration_status_eligible", year)
            & person("ca_wdp_asset_eligible", year)
        )
