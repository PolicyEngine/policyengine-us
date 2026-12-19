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
        total_desired = add(
            person,
            period,
            [
                "traditional_401k_contributions_desired",
                "roth_401k_contributions_desired",
                "traditional_403b_contributions_desired",
                "roth_403b_contributions_desired",
            ],
        )
        self_employed_deferrals = person(
            "allowable_self_employed_pension_elective_deferrals", period
        )
        limit = person("elective_deferral_limit", period)
        remaining_room = max_(limit - self_employed_deferrals, 0)
        denominator = where(total_desired > 0, total_desired, 1)
        return min_(remaining_room / denominator, 1)
