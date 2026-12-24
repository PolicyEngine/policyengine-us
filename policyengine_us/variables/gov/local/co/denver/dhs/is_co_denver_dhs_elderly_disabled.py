from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import SOCIAL_SECURITY_COMPONENTS


class is_co_denver_dhs_elderly_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets the Denver property tax relief age or disability test"
    documentation = "Annual age and disability stand in for full-year status."
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        elderly = person("is_co_denver_dhs_elderly", period)
        disabled = person("is_disabled", period)
        if p.disability_benefits:
            benefits = list(p.disability_benefits)
            if "social_security" in benefits:
                # Once one person's Social Security total is entered, everyone
                # else's total reads as zero, so ask about the parts as well.
                # Each payment is tested by itself and never added up.
                benefits += SOCIAL_SECURITY_COMPONENTS
            received = [add(person, period, [b]) > 0 for b in benefits]
            disabled = disabled & np.logical_or.reduce(received)
        return elderly | disabled
