from policyengine_us.model_api import *


class roth_401k_contributions(Variable):
    value_type = float
    entity = Person
    label = "Roth 401(k) contributions"
    unit = USD
    documentation = (
        "Roth 401(k) contributions after applying the combined 401(k) and "
        "403(b) elective deferral limit. If desired deferrals exceed the "
        "limit, PolicyEngine preserves desired allocation shares by scaling "
        "each deferral in the shared limit group proportionally. If the pretax "
        "cap frees room, requested Roth deferrals are restored proportionally."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/PLAW-107publ16/pdf/PLAW-107publ16.pdf#page=70"

    def formula_2006(person, period, parameters):
        desired = max_(person("roth_401k_contributions_desired", period), 0)
        scale = person("roth_elective_deferral_contribution_scale", period)
        return desired * scale
