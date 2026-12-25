from policyengine_us.model_api import *


class ca_liheap_madera_plan_applies(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "California LIHEAP Madera local priority plan applies"
    defined_for = StateCode.CA
    # PDF pages 191,194
    reference = "https://maderacap.org/wp-content/uploads/2025/10/Agenda-and-Packet-for-October-9-2025-Updated.pdf#page=191"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.csd.liheap.local.madera
        county = spm_unit.household("county_str", period)
        return np.isin(county, p.counties)
