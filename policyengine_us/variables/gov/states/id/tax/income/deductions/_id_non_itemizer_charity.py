from policyengine_us.model_api import *


def _non_negative_cash_50_pct(person, period):
    """Return non-negative cash contributions to 50%-limit organizations."""
    simulation = person.simulation
    if has_input_for_period(
        simulation, "resolved_charitable_cash_donations_50_pct", period
    ):
        return max_(0, person("resolved_charitable_cash_donations_50_pct", period))
    cash_50_explicit = max_(0, person("charitable_cash_donations_50_pct_orgs", period))
    cash_to_non_50 = max_(
        0, person("charitable_cash_donations_non_50_pct_orgs", period)
    )
    cash_total = max_(0, person("charitable_cash_donations", period))
    return where(
        cash_50_explicit > 0,
        cash_50_explicit,
        max_(0, cash_total - cash_to_non_50),
    )


def id_non_itemizer_charitable_deduction(tax_unit, period, parameters):
    """IRC sec. 63(b)(4) / 170(p) non-itemizer deduction incorporated by Idaho.

    Idaho Code section 63-3022(j)(1) incorporates the federal standard deduction
    under IRC section 63. For 2021 and from 2026, section 170(p) allows non-
    itemizing filers and joint spouses to deduct cash gifts to 50%-limit
    organizations up to the statutory dollar cap and contribution-base limit,
    excluding dependent gifts.
    """
    simulation = tax_unit.simulation
    p_ded = parameters(period).gov.irs.deductions
    p_charity = p_ded.itemized.charity
    filing_status = tax_unit("filing_status", period)
    dollar_cap = p_charity.non_itemizers_amount[filing_status]
    non_item_var = simulation.tax_benefit_system.variables.get(
        "charitable_deduction_for_non_itemizers"
    )
    if (
        "charitable_deduction_for_non_itemizers"
        not in p_ded.deductions_if_not_itemizing
        or (non_item_var is not None and non_item_var.is_neutralized)
    ):
        return 0 * tax_unit("standard_deduction", period)
    if has_input_for_period(
        simulation, "charitable_deduction_for_non_itemizers", period
    ):
        return where(
            dollar_cap > 0,
            max_(0, tax_unit("charitable_deduction_for_non_itemizers", period)),
            0,
        )

    person = tax_unit.members
    head = person("is_tax_unit_head", period)
    role = person("tax_unit_role_input", period)
    not_supplied_dependent = role != role.possible_values.DEPENDENT
    joint = filing_status == filing_status.possible_values.JOINT
    joint_spouse = (
        tax_unit.project(joint)
        & person("is_tax_unit_spouse", period)
        & not_supplied_dependent
    )
    dependent = person("is_tax_unit_dependent", period)
    one_person = tax_unit.nb_persons() == 1
    eligible = (
        (head | joint_spouse) & ~dependent & not_supplied_dependent
    ) | tax_unit.project(one_person)
    missing_head = ~tax_unit.any(head) & ~one_person
    if missing_head.any():
        candidates = (
            tax_unit.project(missing_head) & ~joint_spouse & not_supplied_dependent
        )
        holder = simulation.get_holder("is_tax_unit_dependent")
        if not holder.is_derived(period, simulation.branch_name):
            candidates &= ~dependent
        supplied_head = role == role.possible_values.HEAD
        rank_candidates = where(
            tax_unit.project(tax_unit.any(candidates & supplied_head)),
            candidates & supplied_head,
            candidates,
        )
        eligible |= (
            person.get_rank(tax_unit, -person("age", period), rank_candidates) == 0
        )

    cash_50 = _non_negative_cash_50_pct(person, period)
    eligible_cash = tax_unit.sum(where(eligible, cash_50, 0))
    contribution_base = max_(0, tax_unit("positive_agi", period))
    return min_(
        min_(dollar_cap, eligible_cash),
        p_charity.ceiling.all * contribution_base,
    )
