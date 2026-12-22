from policyengine_us.model_api import *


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
    reference = "https://www.govinfo.gov/content/pkg/PLAW-107publ16/pdf/PLAW-107publ16.pdf#page=69"

    def formula(person, period, parameters):
        if period.start.year < 2006:
            desired_contributions = [
                "traditional_401k_contributions_desired",
                "traditional_403b_contributions_desired",
            ]
        else:
            desired_contributions = [
                "traditional_401k_contributions_desired",
                "roth_401k_contributions_desired",
                "traditional_403b_contributions_desired",
                "roth_403b_contributions_desired",
            ]
        total_desired = sum(
            max_(person(variable, period), 0) for variable in desired_contributions
        )
        return min_(
            person("elective_deferral_limit", period) / max_(total_desired, 1),
            1,
        )
