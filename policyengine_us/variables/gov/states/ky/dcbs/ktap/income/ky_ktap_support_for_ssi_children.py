from policyengine_us.model_api import *


class ky_ktap_support_for_ssi_children(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support paid to Kentucky K-TAP members for children receiving SSI"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=135"
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child = person("ky_ktap_is_child", period)
        ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        # In mixed cases the caller can specify the amount for SSI children.
        only_ssi = spm_unit.any(child & ssi) & ~spm_unit.any(child & ~ssi)
        member = person("ky_ktap_benefit_group_member", period)
        support = person("child_support_received", period)
        return where(only_ssi, spm_unit.sum(where(member, support, 0)), 0)
