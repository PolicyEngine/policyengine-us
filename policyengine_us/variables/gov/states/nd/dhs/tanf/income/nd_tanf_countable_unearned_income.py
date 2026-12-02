from policyengine_us.model_api import *


class nd_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = person("nd_tanf_gross_unearned_income", period)
        # Exclude child support assigned to the Child Support Division.
        child_support = add(person, period, ["child_support_received"])
        ssi_child = person("nd_tanf_ssi_child", period)
        return spm_unit.sum(where(ssi_child, 0, gross - child_support))
