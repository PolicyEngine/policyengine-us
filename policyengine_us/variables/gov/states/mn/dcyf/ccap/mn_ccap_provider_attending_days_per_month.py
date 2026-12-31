from policyengine_us.model_api import *


class mn_ccap_provider_attending_days_per_month(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = "day"
    label = "Monthly attendance days with the modeled Minnesota CCAP provider"
    documentation = (
        "A yearly entry applies in every month. If omitted, use the child's "
        "monthly total. If both are missing, estimate days from weekly days "
        "for a matching schedule or from weekly and daily hours. Zero days "
        "alone do not stop the weekly rate. For no care, enter zero for "
        "provider days per month, hours per week and hours per day."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=287"

    def formula(person, period, parameters):
        return person("childcare_attending_days_per_month", period.this_year)
