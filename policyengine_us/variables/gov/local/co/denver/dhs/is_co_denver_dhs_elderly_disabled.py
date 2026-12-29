from policyengine_us.model_api import *


class is_co_denver_dhs_elderly_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets the Denver property tax relief age or disability test"
    documentation = "January age and annual disability stand in for full-year status."
    reference = "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=2"

    def formula(person, period, parameters):
        elderly = person("is_co_denver_dhs_elderly", period)
        disabled = person("is_disabled", period)
        return elderly | disabled
