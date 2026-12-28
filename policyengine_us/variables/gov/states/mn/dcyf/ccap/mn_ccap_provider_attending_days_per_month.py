from policyengine_us.model_api import *


class mn_ccap_provider_attending_days_per_month(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = "day"
    label = "Monthly attendance days with the modeled Minnesota CCAP provider"
    documentation = (
        "Enter the schedule for the provider CCAP pays. Zero means this provider "
        "gives no care. A yearly entry applies in every month. If omitted, "
        "the child's total is used."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=287"

    def formula(person, period, parameters):
        return person("childcare_attending_days_per_month", period.this_year)
