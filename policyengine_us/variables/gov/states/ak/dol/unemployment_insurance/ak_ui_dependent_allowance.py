from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.gov.states._ui_dependent_allowance import parent_id_links
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    prior_schedule_date,
    uses_prior_schedule,
)


def _files_separately(person, year, filer):
    """Whether someone files a return entered as married filing separately.

    Only a married person files one (26 USC 1(d)). The calculated status
    depends on unemployment compensation, so this reads only an entered one.
    """
    if not has_input_for_period(person.simulation, "filing_status", year):
        return np.zeros(person.count, dtype=bool)
    tax = person.tax_unit
    status = tax("filing_status", year)
    files = filer | (tax.nb_persons() == 1)
    return files & (status == status.possible_values.SEPARATE)


def _family_pair(person, year, age, filer, dependent, files_separately):
    """A two-person marital unit can group a filer and dependent or siblings."""
    group = person.marital_unit
    pair = group.nb_persons() == 2
    # For a pair, subtracting one's own row leaves the other member's row.
    row = np.arange(person.count)
    other = np.where(pair, group.sum(row) - row, 0).astype(int)
    unit = person.tax_unit.reference_entity.members_entity_id
    claims = (unit == unit[other]) & (
        (dependent & filer[other]) | (filer & dependent[other])
    )
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    siblings = ((first != 0) & ((first == first[other]) | (first == second[other]))) | (
        (second != 0) & ((second == first[other]) | (second == second[other]))
    )
    family = pair & (claims | siblings)
    # The earlier versions of AS 25.05.171(b) have not been verified.
    if year.start.year < 2026:
        return family, np.zeros(person.count, dtype=bool)

    # A return naming cohabiting spouses can also identify the pair when
    # marital units are missing. Never use a third filer's answer. A return
    # entered as married filing separately holds only one of the spouses.
    tax = person.tax_unit
    home = person.household
    together = tax("cohabitating_spouses", year)
    single = together & (tax.nb_persons() == 1)
    separate = single & (home.sum(single) == 2)
    joint = together & (tax.nb_persons() == 2) & (home.sum(together) == 2)
    # A younger ward can share a return with a married guardian. A false
    # spouse flag filled in because another home supplied one proves nothing.
    not_spouse = reported(person, "is_tax_unit_spouse", year) & ~person(
        "is_tax_unit_spouse", year
    )
    # The head also has a false spouse flag. On a two-person joint return
    # neither filer can be a ward. Only read filing status when entered,
    # since its formula depends on unemployment compensation.
    possible_ward = (
        not_spouse & ~person("is_tax_unit_head", year) & (age < tax.max(age))
    )
    if has_input_for_period(person.simulation, "filing_status", year):
        status = tax("filing_status", year)
        possible_ward = possible_ward & (status != status.possible_values.JOINT)
    joint = joint & ~tax.any(files_separately | possible_ward)
    partner = where(joint, tax.sum(row), home.sum(row * single)) - row
    partner = np.where(joint | separate, partner, 0).astype(int)
    alone = group.nb_persons() == 1
    confirmed = (joint | separate) & (
        (alone & alone[partner]) | (pair & (other == partner))
    )
    other = np.where(confirmed, partner, other)

    # Ages constrain a reported marriage. They never identify a partner.
    younger = min_(age, age[other])
    within_limits = (younger >= 16) & (younger < 18) & (abs(age - age[other]) <= 3)
    role = person("tax_unit_role_input", year)
    claimed = role == role.possible_values.DEPENDENT
    if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
        claimed = claimed | dependent
    ids = person("person_id", year)
    parent = (ids[other] != 0) & ((first == ids[other]) | (second == ids[other]))
    conflict = parent | parent[other] | claimed | claimed[other]

    # A shared ID can name a step-parent. Siblings grouped on a parent's
    # return still need independent evidence of marriage.
    own_returns = (tax.nb_persons() == 1) & (tax.nb_persons()[other] == 1)
    own_pair = (unit == unit[other]) & (tax.nb_persons() == 2)
    declared = pair & ~group("is_couple_inferred_from_ages", year)
    established = declared & (~siblings | own_returns | own_pair)
    married = (established | confirmed) & within_limits & ~conflict
    return family, married


def dependent_count(person, period, p):
    tax_unit = person.tax_unit
    year = period.this_year
    age = person("age", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    files_separately = _files_separately(person, year, filer)
    family, minor_pair = _family_pair(
        person, year, age, filer, dependent, files_separately
    )
    minor_pair = minor_pair | files_separately
    # AS 23.20.350(g) and Benefit Policy Manual, Miscellaneous 120.
    otherwise_married = (
        (state_is_married(person, year) & ~family)
        | person("is_separated", year)
        | (filer & tax_unit("tax_unit_married", year))
    )
    under_limit = age < p.child_age_limit
    newly_married = under_limit & minor_pair & ~otherwise_married
    child = under_limit & ~(otherwise_married | minor_pair)
    first, second = co_resident_parent_indices(person, period)
    at_home = (first >= 0) | (second >= 0)
    _, other_parents = parent_id_links(person, period, count_open_links=True)
    on_return = child & dependent & ~(at_home & other_parents)
    claimant_count = where(filer, tax_unit.sum(on_return), 0)

    # Add each linked child only to parents who did not count them above.
    unit = tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        counted = on_return & filer[parent] & (unit == unit[parent])
        extra = child & (parent >= 0) & ~counted
        claimant_count = claimant_count + np.bincount(
            parent[extra], minlength=person.count
        )
    # The own-child total includes children already counted on the return.
    # Any who do not name the claimant must have an unknown parent.
    # A younger adult or married minor could be part of that total. Use
    # age only to detect ambiguity, never to assign a parent.
    own = person("own_children_in_household", year)
    unnamed = own - linked_child_count(person, year)
    possible = child & (
        (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    )
    named = has_parent_ids(person, year)
    absent_parent = possible & named & ~at_home
    # In a home with parent IDs, a married minor who names nobody there can
    # still be meant.
    settled_minor = newly_married & (at_home | ~person.household.any(named))
    # A step-parent can be close in age. Look for an older spouse even if
    # roles are missing or both spouses report living together on separate
    # returns or file separately. Another home that lists marital units can
    # hide theirs. An older age here can only make the count less certain.
    together = tax_unit("cohabitating_spouses", year) | files_separately
    oldest = max_(tax_unit.max(age), person.marital_unit.max(age))
    oldest = max_(
        oldest, where(together, person.household.max(where(together, age, 0)), 0)
    )
    eligible = person.household.sum(possible) - possible.astype(int)
    ineligible = np.zeros(person.count, dtype=int)
    ambiguous = np.zeros(person.count, dtype=bool)
    rows = np.arange(person.count)
    for member in household_member_indices(person):
        old_enough = (age[member] < age) & (oldest - age[member] >= PARENT_AGE_GAP)
        # The unnamed count already excludes everyone who names the claimant.
        unlinked = (first[member] != rows) & (second[member] != rows)
        excluded = (member >= 0) & ~child[member] & old_enough & unlinked
        ineligible += excluded
        # Recognizing a minor's marriage cannot by itself invalidate a count.
        # Still include that minor when checking whether the total covers everyone.
        ambiguous |= excluded & ~settled_minor[member]
    # The unnamed children come on top of those who name the claimant.
    linked = linked_child_count(person, year, child)
    others = eligible - linked_child_count(person, year, possible)
    clear = ~ambiguous | (unnamed >= others + ineligible)
    use_total = (unnamed > 0) & ~person.household.any(absent_parent) & clear
    claimant_count = where(
        use_total, max_(claimant_count, linked + min_(unnamed, others)), claimant_count
    )
    entered = person("ak_ui_qualifying_children", period)
    return min_(where(entered >= 0, entered, claimant_count), p.max_dependents)


class ak_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.akleg.gov/basis/statutes.asp#25.05.171",
        "https://labor.alaska.gov/unemployment/policy/Misc.html?q=110626",
        # Sections 11 and 18
        "https://www.akleg.gov/basis/Bill/Text/34?Hsid=HB0302Z",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.dependents
        amount = p.amount
        prior = prior_schedule_date(period)
        if prior is not None:
            old = parameters(prior).gov.states.ak.dol.unemployment_insurance.dependents
            amount = where(uses_prior_schedule(person, period), old.amount, amount)
        return dependent_count(person, period, p) * amount
