from policyengine_us.model_api import *


class wi_cts_area_i(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin CTS uses Area I income limits"
    definition_period = MONTH
    reference = "https://www.dhs.wisconsin.gov/publications/p23131-25-01.pdf#page=63"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dhs.ssp.cts
        county = person.household("county", period.this_year)
        # Look up the name of each county that occurs once, not of each person's.
        _, first, index = np.unique(
            np.asarray(county), return_index=True, return_inverse=True
        )
        is_listed = np.isin(county[first].decode_to_str(), p.area_i_counties)
        return is_listed[index] | person.household("wi_cts_tribal_area_i", period)
