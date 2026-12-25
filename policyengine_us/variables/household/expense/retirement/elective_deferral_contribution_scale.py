from policyengine_us.model_api import *


class elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    documentation = (
        "Scale factor applied to desired 401(k) and 403(b) deferrals when "
        "they exceed the combined elective deferral limit. This preserves "
        "desired allocation shares rather than prioritizing any deferral type."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/402#g"

    def formula(person, period, parameters):
        desired_401k = max_(person("traditional_401k_contributions_desired", period), 0)
        desired_401k += max_(person("roth_401k_contributions_desired", period), 0)
        desired_403b = max_(person("traditional_403b_contributions_desired", period), 0)
        desired_403b += max_(person("roth_403b_contributions_desired", period), 0)
        limit = person("elective_deferral_limit", period)
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        # Only 403(b) deferrals can use the long-service increase.
        combined_scale = (limit + allowance) / max_(desired_401k + desired_403b, 1)
        scale_401k = limit / max_(desired_401k, 1)
        return min_(min_(combined_scale, scale_401k), 1)
