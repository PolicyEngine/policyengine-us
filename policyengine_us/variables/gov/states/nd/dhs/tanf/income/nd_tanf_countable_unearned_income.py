from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
    entered_amount,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_unsettled_child_support import (
    support_counts,
)


def _unearned_income(spm_unit, period, counted_support):
    person = spm_unit.members
    gross = person("nd_tanf_gross_unearned_income", period)
    support = person("nd_tanf_child_support_received", period)
    return spm_unit.sum(
        unearned_by_person(person, period, gross - support + counted_support, False)
    )


def annual_unearned(person, period, parameters):
    # All listed sources except ND support are yearly. Avoid losing
    # cents to storage of the monthly total before the income test.
    sources = parameters(period).gov.states.nd.dhs.tanf.income.sources.unearned
    income = np.zeros(person.count, dtype=np.float64)
    for name in sources:
        if name != "nd_tanf_child_support_received":
            income += entered_amount(person(name, period.this_year))
    if support_counts(period):
        support = entered_amount(person("nd_tanf_child_support_received", period))
        excluded = entered_amount(person("nd_tanf_excluded_child_support", period))
        income += max_(support - max_(excluded, 0), 0) * MONTHS_IN_YEAR
    return unearned_by_person(person, period, income, True)


def unearned_by_person(person, period, amount, annual):
    # The income of an SSI recipient, a left-out child or an adult outside the
    # household stays out. A stepparent's counts only in part.
    outside = (
        person("nd_tanf_receives_ssi", period)
        | person("nd_tanf_is_left_out_child", period)
        | person("nd_tanf_is_stepparent", period)
        | person("nd_tanf_is_outside_household", period)
    )
    own_income = where(outside, 0, amount)
    failed = person("nd_tanf_family_resources_ineligible", period)
    step = person("nd_tanf_stepparent_income", period)
    if annual:
        step = entered_amount(step) * MONTHS_IN_YEAR
    return where(failed, 0, own_income + step)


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
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        # All child support is treated as assigned to the Child Support Division.
        # Enter what the family got directly as financial_assistance.
        return _unearned_income(spm_unit, period, 0)

    def formula_2026_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        support = max_(person("nd_tanf_child_support_received", period), 0)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        return _unearned_income(spm_unit, period, max_(support - excluded, 0))
