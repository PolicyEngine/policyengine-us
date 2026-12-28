from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_child_age_category import (
    _age_in_months,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_provider_type import (
    NHCCAPProviderType,
)


class nh_ccap_underage_for_exempt_center(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "Below New Hampshire's scholarship payment age for license-exempt centers"
    reference = (
        "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-C-6910.07",
        "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.payment
        provider_type = person("nh_ccap_provider_type", period)
        return (provider_type == NHCCAPProviderType.LICENSE_EXEMPT_CENTER) & (
            _age_in_months(person, period, parameters) < p.exempt_center_min_age_months
        )
