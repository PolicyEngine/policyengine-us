from policyengine_us.model_api import *


class nd_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ndlegis.gov/admcode/arc202604399.pdf#page=242",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_20_15.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        gross_unearned = add(spm_unit, period, ["nd_tanf_gross_unearned_income"])
        return gross_unearned - add(spm_unit, period, ["child_support_received"])

    def formula_2026_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        gross_unearned = person("nd_tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period)
        excluded_support = person("nd_tanf_excluded_child_support", period)
        exclusion = min_(max_(child_support, 0), max_(excluded_support, 0))
        return spm_unit.sum(gross_unearned - exclusion)
