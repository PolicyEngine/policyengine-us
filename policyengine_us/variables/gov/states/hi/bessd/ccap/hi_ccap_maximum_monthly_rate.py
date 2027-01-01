from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap._exhibits_before_2020 import (
    exhibit_i_rate,
)


class hi_ccap_maximum_monthly_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Hawaii CCAP maximum monthly payment rate per child"
    definition_period = MONTH
    defined_for = "hi_ccap_eligible_child"
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=71"

    def formula(person, period, parameters):
        exhibits = parameters(period).gov.states.hi.bessd.ccap.exhibits_before_2020
        if exhibits.in_effect:
            return exhibit_i_rate(person, period, exhibits)
        p = parameters(period).gov.states.hi.bessd.ccap.rates
        provider_category = person("hi_ccap_provider_category", period)
        age_group = person("hi_ccap_age_group", period)
        hours_tier = person("hi_ccap_hours_tier", period)
        rate = p.rates[provider_category][age_group][hours_tier]
        # Exhibit I's part-time band starts at 1 monthly hour, so a child with
        # no authorized care hours (no care need) receives no payment.
        monthly_care_hours = person("hi_ccap_monthly_care_hours", period)
        return where(monthly_care_hours >= 1, rate, 0)
