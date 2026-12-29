from policyengine_us.model_api import *


class sd_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A03.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A05.html",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("sd_tanf_is_assistance_unit_member", period)
        parent = person("sd_tanf_parent_of_dependent_child", period)
        child = person("sd_tanf_dependent_child", period) & member
        earlier = spm_unit("sd_tanf_uses_earlier_rules", period.this_year)
        child_only = ~earlier & spm_unit.any(child) & ~spm_unit.any(parent)

        # An explicit size can represent a larger unit in schedule calculations.
        size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(~member)
        p = parameters(period).gov.states.sd.dss.tanf.payment_standard
        base_size = np.clip(size, 1, p.max_table_size).astype(int)
        is_shared = spm_unit("sd_tanf_is_shared_living", period)
        parent_amount = where(
            is_shared, p.shared_living[base_size], p.independent_living[base_size]
        )
        amount = where(child_only, p.child_only[base_size], parent_amount)
        increment = p.additional_person_increment * max_(size - p.max_table_size, 0)
        return where(size > 0, amount + increment, 0)
