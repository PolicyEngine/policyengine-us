from policyengine_us.model_api import *


class tx_ccs_provider_part_day_charge(Variable):
    value_type = float
    entity = Person
    label = "Texas CCS published part-day provider charge for blended care"
    documentation = "Daily charge in dollars. Either price limits blended payments. Supply both prices to calculate the bill without an aggregate expense."
    definition_period = MONTH
    default_value = -1
    unit = USD
    defined_for = StateCode.TX
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=23"
