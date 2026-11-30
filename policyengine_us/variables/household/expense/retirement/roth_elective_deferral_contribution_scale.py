from policyengine_us.model_api import *


class roth_elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "Roth 401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    definition_period = YEAR
    documentation = (
        "Applies the shared deferral scale and restores requested Roth "
        "deferrals proportionally when the pretax cap frees room."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=23"
    )

    def formula(person, period, parameters):
        return person("elective_deferral_contribution_scale", period)

    def formula_2026(person, period, parameters):
        shared_scale = person("elective_deferral_contribution_scale", period)
        pretax_scale = person(
            "traditional_elective_deferral_contribution_scale", period
        )
        limit = person("elective_deferral_limit", period)
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        traditional_401k = person("traditional_401k_contributions", period)
        traditional_403b = person("traditional_403b_contributions", period)
        roth_401k = max_(person("roth_401k_contributions_desired", period), 0)
        roth_403b = max_(person("roth_403b_contributions_desired", period), 0)

        roth_desired = roth_401k + roth_403b
        room = max_(limit + allowance - traditional_401k - traditional_403b, 0)
        room_401k = max_(limit - traditional_401k, 0)
        roth_scale = room / where(roth_desired > 0, roth_desired, 1)
        roth_401k_scale = where(
            roth_401k > 0, room_401k / where(roth_401k > 0, roth_401k, 1), 1
        )
        restored_scale = min_(min_(roth_scale, roth_401k_scale), 1)
        return where(pretax_scale < shared_scale, restored_scale, shared_scale)
