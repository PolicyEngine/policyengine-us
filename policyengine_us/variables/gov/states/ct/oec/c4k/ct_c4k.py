from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ct_c4k(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible"
    label = "Connecticut Care 4 Kids subsidy amount"
    documentation = (
        "Each eligible child's payment stops at the charge entered for that child "
        "in pre_subsidy_childcare_expenses, and one child's charge never pays for "
        "another child. What spm_unit_pre_subsidy_childcare_expenses holds beyond "
        "the children's charges goes to the children in care whose charge is left "
        "out. If none is left out, it goes to the children in care with a charge "
        "of 0, because that 0 may stand for an unknown charge. If every child in "
        "care has a charge above 0, it pays for nobody. The model can't tell "
        "whose care costs how much of it, so it shares the eligible children's "
        "part in proportion to their rates."
    )
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
        "https://www.ctoec.org/care-4-kids-regulations/#17b-749-13",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        person = spm_unit.members
        eligible_child = person("ct_c4k_eligible_child", period)
        weekly_rate = person("ct_c4k_payment_rate", period)
        # A child is in care if eligible or if hours of care are entered.
        has_hours = person("childcare_hours_per_week", period.this_year) > 0
        is_child = person("is_child", period.this_year)
        in_care = eligible_child | (is_child & has_hours)

        charge_name = "pre_subsidy_childcare_expenses"
        charge = person(charge_name, period)
        family_total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        bill = where(family_total > 0, family_total, spm_unit.sum(charge))

        # A dependent who needs care keeps their own bill even as a parent.
        # Outside care, a self-sufficient parent can report a payer's bill.
        # Check the parent signals even if another family supplied is_parent.
        disabled = person("is_disabled", period.this_year)
        dependent = person("is_tax_unit_dependent", period.this_year)
        needs_care = disabled | person("is_incapable_of_self_care", period.this_year)
        pays = (
            person("is_tax_unit_head_or_spouse", period.this_year)
            | person("is_parent", period.this_year)
            | (person("own_children_in_household", period.this_year) > 0)
            | (linked_child_count(person, period.this_year) > 0)
        )
        # An omitted charge is -0.0, distinct from reported free care.
        itemized = (
            (in_care | (dependent & needs_care) | ((is_child | needs_care) & ~pays))
            & ~np.signbit(charge)
            & has_input_for_period(person.simulation, charge_name, period.this_year)
        )
        own_charge = where(itemized, charge, 0)

        # 17b-749-13(a)(3) pays each eligible child the lesser of the rate and
        # the provider's charge. An ineligible child has no rate.
        child_cost = min_(weekly_rate * p.weeks_per_month, own_charge)
        itemized_cost = spm_unit.sum(child_cost)

        # The rest of the bill can't be told apart by child. It goes to the
        # children in care without a charge or, if there are none, to those with
        # a 0, which may stand for an unknown charge. Each of them counts the
        # same, but only the eligible children's part counts. That part is held
        # against the sum of their rates, which is the same as sharing it in
        # proportion to their rates. Equal parts, each held against the child's
        # own rate, are nearer to the policy for 73 of 400 made-up families with
        # three children and further from it for 124.
        omitted = in_care & ~itemized
        other = where(
            spm_unit.project(spm_unit.any(omitted)),
            omitted,
            in_care & (own_charge == 0),
        )
        other_bill = max_(bill - spm_unit.sum(own_charge), 0)
        eligible_share = spm_unit.sum(other & eligible_child) / max_(
            spm_unit.sum(other), 1
        )
        other_rate = spm_unit.sum(where(other, weekly_rate, 0)) * p.weeks_per_month
        other_cost = min_(other_rate, other_bill * eligible_share)
        capped_cost = min_(itemized_cost + other_cost, bill)

        family_fee = spm_unit("ct_c4k_family_fee", period)
        return max_(capped_cost - family_fee, 0)
