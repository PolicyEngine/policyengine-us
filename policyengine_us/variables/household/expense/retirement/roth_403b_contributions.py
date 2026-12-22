from policyengine_us.model_api import *


class roth_403b_contributions(Variable):
    value_type = float
    entity = Person
    label = "Roth 403(b) contributions"
    unit = USD
    documentation = (
        "Roth 403(b) contributions after applying the combined 401(k) and "
        "403(b) elective deferral limit. If desired deferrals exceed the "
        "limit, PolicyEngine preserves desired allocation shares by scaling "
        "each deferral in the shared limit group proportionally."
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/PLAW-107publ16/pdf/PLAW-107publ16.pdf#page=70"

    def formula_2006(person, period, parameters):
        desired = person("roth_403b_contributions_desired", period)
        scale = person("elective_deferral_contribution_scale", period)
        return max_(desired, 0) * scale
