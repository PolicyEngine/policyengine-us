from policyengine_us.model_api import *


class tx_ccs_provider_full_day_charge(Variable):
    value_type = float
    entity = Person
    label = "Texas CCS published full-day provider charge for blended care"
    documentation = "Daily charge in dollars. Supply both daily charges to apply the separate caps for blended care."
    definition_period = MONTH
    default_value = -1
    unit = USD
    defined_for = StateCode.TX
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=23"
