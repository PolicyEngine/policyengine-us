from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    documentation = (
        "Scale factor applied to desired 401(k) and 403(b) deferrals when "
        "they exceed the combined elective deferral limit. This preserves "
        "desired allocation shares rather than prioritizing any deferral type. "
        "Negative requests count as zero. Designated Roth requests enter the "
        "shared limit in 2006."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/402#g",
        "https://www.govinfo.gov/content/pkg/PLAW-107publ16/pdf/PLAW-107publ16.pdf#page=69",
    )

    def formula(person, period, parameters):
        allowance = person("k403b_usable_long_service_catch_up_allowance", period)
        return elective_deferral_scales(person, period, parameters, allowance)[0]
