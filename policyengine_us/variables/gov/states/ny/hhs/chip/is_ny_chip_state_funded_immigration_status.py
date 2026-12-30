from policyengine_us.model_api import *


class is_ny_chip_state_funded_immigration_status(Variable):
    value_type = bool
    entity = Person
    label = (
        "Has an additional state-funded New York Child Health Plus immigration status"
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/PBH/2511"

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.chip
        status = person("immigration_status", period)
        return np.isin(status.decode_to_str(), p.state_funded_immigration_statuses)
