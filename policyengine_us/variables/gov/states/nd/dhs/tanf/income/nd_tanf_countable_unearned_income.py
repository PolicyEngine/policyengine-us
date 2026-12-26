from policyengine_us.model_api import *


def _unearned_income(spm_unit, period, counted_support):
    person = spm_unit.members
    gross = person("nd_tanf_gross_unearned_income", period)
    support = person("nd_tanf_child_support_received", period)
    excluded = person("nd_tanf_receives_ssi", period) | person(
        "nd_tanf_family_resources_ineligible", period
    )
    return spm_unit.sum(where(excluded, 0, gross - support + counted_support))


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
        # All child support is treated as assigned to the Child Support Division.
        return _unearned_income(spm_unit, period, 0)

    def formula_2026_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        support = max_(person("nd_tanf_child_support_received", period), 0)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        return _unearned_income(spm_unit, period, max_(support - excluded, 0))
