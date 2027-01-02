from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_unsettled_child_support import (
    support_counts,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_child_support_income import (
    allocate_support,
)


def _support_to_count(person, period):
    """Return the support that counts, and where only a part of it does."""
    if not support_counts(period):
        # All child support is treated as assigned to the Child Support Division.
        # Enter what the family got directly as financial_assistance.
        return 0, None
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    mixed = (excluded > 0) & (excluded < support)
    return max_(support - excluded, 0), mixed


def unearned_by_person(person, period):
    counted_support, mixed = _support_to_count(person, period)
    gross = person("nd_tanf_gross_unearned_income", period)
    support = person("nd_tanf_child_support_received", period)
    # The income of an SSI recipient, a left-out child or an adult outside the
    # household stays out. A stepparent's counts only in part.
    outside = (
        person("nd_tanf_receives_ssi", period)
        | person("nd_tanf_is_left_out_child", period)
        | person("nd_tanf_is_stepparent", period)
        | person("nd_tanf_is_minor_caretakers_parent", period)
        | person("nd_tanf_is_outside_household", period)
    )
    failed = person("nd_tanf_family_resources_ineligible", period)
    # The state's own entry already holds each person's support.
    entered = has_input_for_period(
        person.simulation, "nd_tanf_child_support_received", period
    )
    if mixed is not None and not entered:
        own_support = counted_support
        # Move partly excluded support only if all receipts belong to children
        # whose income counts in this grant.
        counted_support = allocate_support(
            person,
            period,
            counted_support,
            person("nd_tanf_receives_ssi", period),
            mixed,
            ~outside & ~failed,
        )
        # An exclusion can stand on the child. What the child's own support
        # doesn't use up covers the support that moves to the child.
        excluded = person("nd_tanf_excluded_child_support", period)
        unused = max_(excluded - max_(support, 0), 0)
        moved = max_(counted_support - own_support, 0)
        counted_support = counted_support - min_(unused, moved)
    own_income = where(outside, 0, gross - support + counted_support)
    income = own_income + person("nd_tanf_stepparent_income", period)
    return where(failed, 0, income)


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
        return spm_unit.sum(unearned_by_person(spm_unit.members, period))
