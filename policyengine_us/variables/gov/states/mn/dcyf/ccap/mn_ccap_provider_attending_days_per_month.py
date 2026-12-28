from policyengine_us.model_api import *


class mn_ccap_provider_attending_days_per_month(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = "day"
    label = "Monthly attendance days with the modeled Minnesota CCAP provider"
    documentation = (
        "Supply provider-specific attendance when a child uses more than one provider."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=287"

    def formula(person, period, parameters):
        return person("childcare_attending_days_per_month", period.this_year)
