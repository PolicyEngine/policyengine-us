from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    is_parent_of_child_in_spm_unit,
)
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    adult_parent,
    is_dependent_child,
    outside_relative,
    parents_absent,
    receives_ssi,
    unnamed_parent,
)


def grantee_spouse(person, period, member, child):
    year = period.this_year
    pair = person.marital_unit
    identified = (pair.nb_persons() == 2) & ~pair("is_couple_inferred_from_ages", year)
    # is_married can itself be calculated from an age-based tax pairing.
    family = person.family
    reported = year in person.simulation.get_holder("is_married").get_input_periods(
        person.simulation.branch_name
    )
    married = reported & family("is_married", year) & (family.sum(~child) == 2)
    families = family.reference_entity.members_entity_id
    pairs = pair.reference_entity.members_entity_id
    units = person.spm_unit.reference_entity.members_entity_id
    grantee = member & person("tn_ff_is_included_caretaker", period)
    spouse = person.filled_array(False)
    for row in household_member_indices(person):
        local = (row >= 0) & (units[row] == units) & grantee[row]
        spouse |= local & (
            (identified & (pairs[row] == pairs))
            | (married & (families[row] == families))
        )
    return spouse & ~member & ~child


def income_sources(person, period, parameters):
    # 1240-01-50-.13(7)-(8). A sanctioned parent's income remains available.
    member = person("tn_ff_is_assistance_unit_member", period)
    child = is_dependent_child(person, period, parameters)
    parent = adult_parent(person, period, child)
    status = person("is_citizen_or_legal_immigrant", period.this_year)
    ssi = receives_ssi(person, period)
    penalized = (parent | unnamed_parent(person, period, child, parent)) & ~member
    full = member | (penalized & status & ~ssi)
    relative = outside_relative(person, period, child, parent, parameters)
    deem = ~member & ~child & ~ssi & ~relative & ~status
    absent = parents_absent(person, period, child)
    # .13(7)(f) counts the spouse in full. Under (8)(b), an excluded
    # nonparent relative's own income otherwise stays outside the group.
    full |= absent & ~ssi & grantee_spouse(person, period, member, child)
    return full, deem & ~absent, child


def entered_totals(person, period, name):
    # A sparse monthly input leaves zeros for everyone else. Use the
    # annual sources for those people, preserving explicitly entered zeros.
    simulation = person.simulation
    if period not in simulation.get_holder(name).get_input_periods(
        simulation.branch_name
    ):
        return person.filled_array(False)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    entered = []
    for row in situation.get("people", {}).values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(str(period.this_year)))
        entered.append(value is not None)
    if not any(entered) or person.count % len(entered):
        # Direct array inputs cover every person.
        return person.filled_array(True)
    return np.tile(entered, person.count // len(entered))


def monthly_income(person, period, parameters, kind):
    # Recover cents before summing float32 inputs. TANF totals entered
    # directly are monthly, while each underlying source is annual.
    name = f"tanf_gross_{kind}_income"
    entered = entered_totals(person, period, name)
    cents = np.zeros(person.count)
    if not entered.all():
        sources = parameters(period).gov.hhs.tanf.cash.income.sources
        for source in getattr(sources, kind):
            cents += np.rint(person(source, period.this_year).astype(float) * 100)
    if entered.any():
        monthly = person(name, period).astype(float)
        cents[entered] = np.rint(monthly[entered] * 100) * MONTHS_IN_YEAR
    return cents / (100 * MONTHS_IN_YEAR)


def net_earnings(person, period, parameters, child, earnings):
    # .16(1)(b)1 excludes student wages after the gross test. Then
    # .16(1)(c)5 applies the disregard separately to each earner.
    year = period.this_year
    student = person("is_full_time_student", year) | person(
        "is_in_secondary_school", year
    )
    parent = is_parent_of_child_in_spm_unit(person, year, child)
    included = where(child & student & ~parent, 0, earnings)
    p = parameters(period).gov.states.tn.dhs.ff.income.deductions
    return max_(included - p.earned_income_disregard, 0)


def group_earnings(spm_unit, period, parameters, *, net=False):
    person = spm_unit.members
    full, _, child = income_sources(person, period, parameters)
    earnings = monthly_income(person, period, parameters, "earned")
    if net:
        earnings = net_earnings(person, period, parameters, child, earnings)
    return spm_unit.sum(where(full, earnings, 0))


def excluded_dependents(person, period, deem, child, full):
    # .13(7)(d)1(iii): use actual claims, never inferred tax roles.
    year = period.this_year
    role = person("tax_unit_role_input", year)
    roles = role.possible_values
    tax = person.tax_unit
    supplied = tax.all(role != roles.UNSPECIFIED)
    filer = (
        deem
        & adult_parent(person, period, child)
        & ((role == roles.HEAD) | (role == roles.SPOUSE))
    )
    units = person.spm_unit.reference_entity.members_entity_id
    returns = tax.reference_entity.members_entity_id
    claimed = person.filled_array(False)
    for row in household_member_indices(person):
        claimed |= (
            (row >= 0) & filer[row] & (units[row] == units) & (returns[row] == returns)
        )
    return ~full & (child | (supplied & claimed & (role == roles.DEPENDENT)))


def group_unearned_income(spm_unit, period, parameters):
    person = spm_unit.members
    full, deem, child = income_sources(person, period, parameters)

    earned = monthly_income(person, period, parameters, "earned")
    unearned = monthly_income(person, period, parameters, "unearned")
    # Support belongs to the children even when paid to an excluded adult.
    support = np.rint(
        person("child_support_received", period.this_year).astype(float) * 100
    ) / (100 * MONTHS_IN_YEAR)
    direct = spm_unit.sum(where(full, unearned, where(child, 0, support)))

    p = parameters(period).gov.states.tn.dhs.ff
    expense = p.income.deductions.deeming_work_expense
    available = spm_unit.sum(
        where(deem, max_(earned - expense, 0) + unearned - support, 0)
    )
    dependents = excluded_dependents(person, period, deem, child, full)
    size = spm_unit.sum(deem | dependents).astype(int)
    capped = min_(max_(size, 1), p.payment.max_family_size)
    allowance = p.payment.consolidated_need_standard[capped]
    deemed = max_(available - allowance, 0)
    return direct + deemed
