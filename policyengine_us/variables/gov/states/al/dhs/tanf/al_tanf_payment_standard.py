from policyengine_us.model_api import *


class al_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF payment standard"
    definition_period = MONTH
    reference = (
        # Rule 660-2-2-.36, PDF pages 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=27",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=23",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.al.dhs.tanf
        unit_size = spm_unit("spm_unit_size", period.this_year)
        person = spm_unit.members
        eligible_child = person("al_tanf_eligible_child", period)
        immigration = person("al_tanf_immigration_status_eligible", period)
        parent = person("is_parent", period.this_year)
        # Preserve the standalone financial test for units without a child.
        # In a qualifying family only children and parents enter the grant.
        included = where(
            person.spm_unit.any(eligible_child),
            eligible_child | (parent & immigration),
            immigration,
        )
        eligible_size = unit_size - spm_unit.sum(~included).astype(int)
        table_size = np.clip(eligible_size, 1, p.max_unit_size)
        return where(eligible_size > 0, p.payment_standard[table_size], 0)
