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
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_20_15_02.htm",
        # Edition of October 2023, in force until March 2026
        "https://www.nd.gov/dhs/policymanuals/40019/Archive%20Documents/2026/26.1/400_19_55_20_15_02.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = person("nd_tanf_gross_unearned_income", period)
        support = person("nd_tanf_child_support_received", period)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        counted_support = max_(max_(support, 0) - excluded, 0)
        # Neither is in the household: an SSI recipient and a left-out child.
        outside = person("nd_tanf_receives_ssi", period) | person(
            "nd_tanf_is_left_out_child", period
        )
        # Child support is the income of the child it is for (400-19-55-20-15-02).
        # So an amount entered for a caretaker stays out if every child gets SSI,
        # and counts if another child is there, even if the caretaker gets SSI.
        is_caretaker = person("nd_tanf_is_caretaker", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        is_child = qualifies & ~is_caretaker
        for_children = is_caretaker & person.spm_unit.any(is_child)
        left_out = where(
            for_children, ~person.spm_unit.any(is_child & ~outside), outside
        )
        own_income = where(outside, 0, gross - support)
        return spm_unit.sum(own_income + where(left_out, 0, counted_support))
