from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_income_test,
)


def _cannot_claim_earner(person, period, earner, candidate):
    # IRC 152(c)(2): disability does not waive the qualifying child
    # relationship test. The caller checks qualifying relatives separately.
    # The count identifies the payer only if every other member is a child.
    household = person.household
    nb_persons = household.nb_persons()
    parent = earner & (person("own_children_in_household", period) >= nb_persons - 1)
    home_id = household.members_entity_id
    same_home = person.tax_unit.max(where(earner, home_id, -1)) == home_id
    excluded = (nb_persons >= 2) & person.tax_unit.any(parent)
    head = person("is_household_head", period)
    partner = person("is_unmarried_partner_of_household_head", period)
    # In a two-person home the partner identifies the other member as head.
    head = head | ((nb_persons == 2) & ~partner & household.any(partner))
    excluded |= (partner & person.tax_unit.any(head & earner)) | (
        head & person.tax_unit.any(partner & earner)
    )
    excluded &= same_home

    # Intervening generations may file separately. Keep the original
    # candidate's row throughout the walk, even across tax units.
    parents = [
        where(home >= 0, home, unit)
        for home, unit in zip(
            co_resident_parent_indices(person, period),
            tax_unit_parent_indices(person, period),
        )
    ]
    units = person.tax_unit.members_entity_id
    for payer in np.flatnonzero(candidate & ~excluded):
        pending = [payer]
        seen = {payer}
        while pending:
            child = pending.pop()
            for slot in parents:
                ancestor = slot[child]
                if ancestor < 0 or ancestor in seen:
                    continue
                if earner[ancestor] and units[ancestor] == units[payer]:
                    excluded[payer] = True
                    pending.clear()
                    break
                seen.add(ancestor)
                pending.append(ancestor)
    return excluded


def _reported_totals(tax_unit, period):
    simulation = tax_unit.simulation
    name = "investment_in_529_plan"
    if not has_input_for_period(simulation, name, period):
        return np.zeros(tax_unit.count, dtype=bool)
    # Core fills omitted rows with zero. Preserve an explicit zero override.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("tax_units")
    # An array set after the situation was built supplies every row.
    later = getattr(simulation.get_holder(name), "_ltss_set_inputs", None) or ()
    if not rows or any(set_period == period for _, set_period in later):
        return np.ones(tax_unit.count, dtype=bool)
    entered = []
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        entered.append(value is not None)
    if not any(entered):
        return np.ones(tax_unit.count, dtype=bool)
    # Append a blank row for each unlisted person the builder puts on a new return.
    listed = [row.get("members", []) for row in rows.values()]
    listed = {
        name
        for members in listed
        for name in ([members] if isinstance(members, str) else members)
    }
    people = situation.get("people") or {}
    entered += [False] * sum(name not in listed for name in people)
    # Omitted rows hold zero, so any other amount was supplied.
    supplied = tax_unit(name, period) != 0
    if tax_unit.count % len(entered):
        return supplied
    return np.tile(entered, tax_unit.count // len(entered)) | supplied


class co_collegeinvest_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado collegeinvest subtraction"
    unit = USD
    documentation = (
        "The tax unit reports a total contribution and a beneficiary count, "
        "which defaults to one. The model applies a combined limit. Enter "
        "co_collegeinvest_contributions_over_limit when payments for any "
        "beneficiary exceed the individual limit. Leaving excess blank "
        "assumes zero and may overstate the subtraction for uneven payments. "
        "The joint limit applies to the couple together. A beneficiary funded "
        "by both spouses counts once, so enter that beneficiary in "
        "count_529_contribution_beneficiaries for one spouse only. A "
        "dependent's count and payments are left out. An entered tax unit "
        "total replaces individual payments for that return only and must "
        "exclude dependent payments. On nonjoint returns, supplied roles or "
        "an explicit head identify the filer. When two adults paid different "
        "amounts, a total matching one payment selects that adult's count "
        "if consistent with the dependency rules. Otherwise assume the sole "
        "earner at or above the federal exemption amount files, even if "
        "disabled. Enter tax_unit_role_input when a sibling claims that "
        "earner. In other cases, count the head's "
        "payments or, if the head paid nothing, "
        "the other adult's payments."
    )
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104AD_2022.pdf#page=1",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=12",
        # C.R.S. 39-22-104(4)(i)(II)(B)-(C), PDF pages 392-393.
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=392",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        members = tax_unit.members
        payments = members("investment_in_529_plan_indv", period).astype(float)
        payments = max_(payments.round(2), 0)
        counts = members("count_529_contribution_beneficiaries", period)
        filers = ~members("is_tax_unit_dependent", period)
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        head = members("is_tax_unit_head", period)
        supplied = tax_unit("tax_unit_roles_supplied", period)
        if has_input_for_period(tax_unit.simulation, "is_tax_unit_head", period):
            supplied = supplied | tax_unit.any(head)

        # Gross income at the exemption amount normally rules out a qualifying
        # relative (IRC 152(d)(1)(B)). A permanently and totally disabled adult
        # can still be a qualifying child at any age (152(c)(3)(B)).
        income = members("irs_gross_income", period).astype(float).round(2)
        income = where(members("is_tax_unit_head_or_spouse", period), income, 0)
        limit = parameters(period).gov.irs.income.exemption.amount
        only = tax_unit.sum(income > 0) == 1
        disabled = members("is_permanently_and_totally_disabled", period)
        earner = tax_unit.project(only) & (income >= limit)
        reported = _reported_totals(tax_unit, period)
        investment_amount = max_(tax_unit("investment_in_529_plan", period), 0)
        # Compare stored annual payments in double precision to the cent.
        # A total alone cannot tell which adult's beneficiaries to count.
        total = investment_amount.astype(float).round(2)
        paid = filers & (payments > 0)
        match = paid & (payments == tax_unit.project(total))
        unique = reported & ~joint & ~supplied & (tax_unit.sum(paid) == 2)
        unique &= tax_unit.sum(match) == 1
        candidate = match & tax_unit.project(unique) & ~earner
        conflict = candidate & tax_unit.project(tax_unit.any(earner))
        if np.any(conflict):
            eligible = tax_unit.project(tax_unit.any(earner & disabled))
            excluded = _cannot_claim_earner(members, period, earner, conflict)
            # IRC 152(d)(4): even when the payer cannot claim the earner
            # as a child, qualifying workshop wages can allow a relative.
            workshop = (
                earner & disabled & (members("sheltered_workshop_pay", period) > 0)
            )
            if np.any(workshop):
                relative = workshop & meets_qualifying_relative_income_test(
                    members,
                    period,
                    parameters,
                    income,
                    limit,
                    includes_care_benefits=True,
                )
                relative &= members(
                    "tax_filer_provides_over_half_of_support", period
                ) | members("is_claimed_under_multiple_support_agreement", period)
                partner = members("is_unmarried_partner_of_household_head", period)
                resident = members("lived_with_tax_filer_all_year", period) & members(
                    "eitc_child_lived_with_taxpayer_more_than_half_year", period
                )
                relative &= ~tax_unit.project(tax_unit.any(partner)) | resident
                excluded &= ~tax_unit.project(tax_unit.any(relative))
            candidate &= ~conflict | (eligible & ~excluded)
        earner = where(tax_unit.project(tax_unit.any(candidate)), candidate, earner)
        filer = where(tax_unit.project(supplied), head & filers, earner)
        # Core can store false head flags here for another family's entry.
        identified = ~joint & tax_unit.any(filer)

        # Ambiguous nonjoint returns keep the head unless only others paid.
        head_pays = tax_unit.any(head & (payments > 0))
        others_pay = tax_unit.any(filers & (payments > 0)) & ~head_pays
        payer = where(tax_unit.project(others_pay), filers & (payments > 0), head)
        counted = filers & (tax_unit.project(joint) | payer)
        counted = where(tax_unit.project(identified), filer, counted)
        if not np.all(reported):
            individual = tax_unit.sum(payments * counted)
            investment_amount = where(reported, investment_amount, individual)
        p = parameters(
            period
        ).gov.states.co.tax.income.subtractions.collegeinvest_contribution
        # Only unresolved returns use the larger count with a reported total.
        use_all = reported & ~identified
        beneficiaries = where(
            joint,
            tax_unit.sum(counts * filers),
            tax_unit.max(counts * where(tax_unit.project(use_all), filers, counted)),
        )
        cap = p.max_amount[filing_status] * max_(beneficiaries, 1)
        excess = tax_unit("co_collegeinvest_contributions_over_limit", period)
        # Before the cap took effect, no payment could exceed it.
        excess = where(np.isfinite(cap), max_(excess, 0), 0)
        return min_(max_(investment_amount - excess, 0), cap)
