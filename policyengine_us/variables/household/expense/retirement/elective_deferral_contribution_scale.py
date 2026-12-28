from policyengine_us.model_api import *


class elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    documentation = (
        "Scale factor applied to desired 401(k) and 403(b) deferrals when "
        "they exceed the elective deferral room left after reported self-employed "
        "plan deferrals. Scaling preserves the desired allocation shares."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm"

    def formula(person, period, parameters):
        desired_401k = max_(person("traditional_401k_contributions_desired", period), 0)
        desired_401k += max_(person("roth_401k_contributions_desired", period), 0)
        desired_403b = max_(person("traditional_403b_contributions_desired", period), 0)
        desired_403b += max_(person("roth_403b_contributions_desired", period), 0)
        limit = person("elective_deferral_limit", period)
        reported = person("self_employed_pension_elective_deferrals", period)
        limit = max_(limit - max_(reported, 0), 0)
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        # Only 403(b) deferrals can use the long-service increase.
        total = desired_401k + desired_403b
        combined_scale = (limit + allowance) / where(total > 0, total, 1)
        scale_401k = where(
            desired_401k > 0, limit / where(desired_401k > 0, desired_401k, 1), 1
        )
        return min_(min_(combined_scale, scale_401k), 1)
