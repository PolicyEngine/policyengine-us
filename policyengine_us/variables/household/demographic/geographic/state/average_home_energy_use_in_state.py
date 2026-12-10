from policyengine_us.model_api import *


class average_home_energy_use_in_state(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Average energy use per home in state"
    documentation = (
        "Average site energy use of a single-family home in the household's "
        "state, in monthly kilowatt hour-equivalents, matching the monthly "
        "units of current_home_energy_use."
    )
    unit = "kWh/month"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/18795",
        "https://www.energy.gov/scep/slsc/home-energy-rebate-program/articles/homes-measured-path-incentive-payment-calculator",
    )

    def formula(household, period, parameters):
        state_code = household("state_code", period)
        p = parameters(period).gov.doe.residential_efficiency_electrification_rebate
        return p.average_home_energy_use[state_code] / MONTHS_IN_YEAR
