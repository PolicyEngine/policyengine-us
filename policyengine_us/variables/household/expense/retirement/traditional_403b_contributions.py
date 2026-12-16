from policyengine_us.model_api import *


class traditional_403b_contributions(Variable):
    value_type = float
    entity = Person
    label = "Traditional 403(b) contributions"
    unit = USD
    documentation = (
        "Traditional 403(b) contributions after applying the combined "
        "401(k) and 403(b) elective deferral limit. If desired deferrals "
        "exceed the limit, PolicyEngine preserves desired allocation shares "
        "by scaling each deferral in the shared limit group proportionally. "
        "A separate pretax cap applies when catch-up deferrals must be Roth."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/402#g"

    def formula(person, period, parameters):
        desired = max_(person("traditional_403b_contributions_desired", period), 0)
        scale = where(
            person("k403b_roth_catch_up_required", period),
            person("traditional_elective_deferral_contribution_scale", period),
            person("elective_deferral_contribution_scale", period),
        )
        return desired * scale
