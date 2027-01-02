from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.eligibility.vt_reach_up_dependent_child import (
    dependent_child_status,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered,
    resolved,
)


class vt_reach_up_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Vermont Reach Up eligible"
    definition_period = MONTH
    reference = "https://legislature.vermont.gov/statutes/section/33/011/01101"
    defined_for = StateCode.VT

    def formula(spm_unit, period, parameters):
        people = spm_unit.members
        demographic_eligible = spm_unit.any(
            resolved(
                people,
                period,
                "vt_reach_up_dependent_child",
                lambda members, month: dependent_child_status(
                    members, month, parameters
                ),
            )
            | people("is_pregnant", period)
        )
        # Preserve a supplied demographic decision for that unit alone.
        supplied = entered(spm_unit, "is_demographic_tanf_eligible", period)
        if np.any(supplied):
            demographic_eligible = where(
                supplied,
                spm_unit("is_demographic_tanf_eligible", period),
                demographic_eligible,
            )
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("vt_reach_up_income_eligible", period)
        resources_eligible = spm_unit("vt_reach_up_resources_eligible", period)
        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
