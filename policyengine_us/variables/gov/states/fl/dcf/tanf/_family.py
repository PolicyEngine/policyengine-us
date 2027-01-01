import numpy as np
from policyengine_core.populations import GroupPopulation, Population
from policyengine_core.projectors import EntityToPersonProjector

from policyengine_us.model_api import (
    MONTH,
    MONTHS_IN_YEAR,
    add,
    has_input_for_period,
    max_,
    select,
    where,
)
from policyengine_us.variables.gov.states.fl.dcf.tanf.income._rounding import (
    monthly_average,
    sum_monthly_averages,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)

# A person who was younger than this at a child's birth isn't taken for the
# child's parent. No rule sets the number. It is the model's assumption.
YOUNGEST_PARENT_AGE = 13


def reached_age_limit(person, period, parameters):
    """Whether a person is 18, or 19 in high school, or older this month."""
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    full_time = person("fl_tca_is_full_time_high_school_student", period)
    return person("age_in_month", period) >= where(full_time, p.student, p.non_student)


def has_parent_at_home(person, period):
    """Whether a parent id names somebody in the household."""
    parent_1, parent_2 = co_resident_parent_indices(person, period)
    return (parent_1 >= 0) | (parent_2 >= 0)


def gets_ssi(person, period):
    """Whether a person receives SSI (rule 65A-4.208(5)(a))."""
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def entered_units(population):
    """The row of the SPM unit in which each person was entered."""
    return population.simulation.populations["spm_unit"].members_entity_id


def tied_to_family(person, period, minor, first, second):
    """Whether a parent ID ties each person to a parent or child at home."""
    age = person("age", period.this_year)
    can_have_parent = person.household.max(age) - age >= YOUNGEST_PARENT_AGE
    tied = (first >= 0) | (second >= 0)
    tied |= (linked_child_count(person, period) > 0) & ~(minor & can_have_parent)
    return tied


def family_units(person, period, parameters):
    """The row of the SPM unit in which each person's family gets its one grant.

    A minor child is in one group with the parents and minor siblings in the home
    (rule 65A-4.208(2)). So if a parent id links a minor child to somebody in another
    SPM unit, the parents and children whom ids link belong together in one: the unit
    with the fewest other people, then the one with the most of these children, then
    the first. Everybody else stays where they were entered, and ages move nobody.

    Four kinds of households stay as they were entered. In the first, the ids don't
    tie everybody to a parent or a child at home, or no id names the own parent of a
    teen parent although somebody is old enough. Then somebody can be another parent
    or have another family. In the second, somebody is an ineligible noncitizen, part
    of whose income Florida counts. In the third, a teen parent's own parent has
    another minor child, so she belongs to that family. Without one, she and her
    child can have a grant of their own (DCF 2220.0404.04). In the fourth, two
    families would share an SPM unit, which has one grant.
    """
    unit = entered_units(person)
    first, second = co_resident_parent_indices(person, period)
    minor = ~reached_age_limit(person, period, parameters)
    minor &= person.marital_unit.nb_persons() < 2
    teen_parent = minor & (linked_child_count(person, period, minor) > 0)
    linked = [minor & ~teen_parent & (named >= 0) for named in (first, second)]
    child = np.concatenate([np.flatnonzero(rows) for rows in linked])
    parent = np.concatenate([first[linked[0]], second[linked[1]]])
    if np.all(unit[child] == unit[parent]):
        return unit

    # Everybody starts as a family of one, and each link joins two families.
    family = np.arange(person.count)
    while np.any(family[child] != family[parent]):
        joined = np.minimum(family[child], family[parent])
        np.minimum.at(family, child, joined)
        np.minimum.at(family, parent, joined)
    _, place = np.unique(family * (unit.max() + 1) + unit, return_inverse=True)
    others = np.bincount(unit)[unit] - np.bincount(place)[place]
    children = np.bincount(place, weights=minor)[place]
    order = np.lexsort((-children, others, family))
    label, start = np.unique(family[order], return_index=True)
    chosen = unit[order[start]]
    home = unit.copy()
    home[label] = chosen
    home = home[family]
    has_minor = np.bincount(family, weights=minor)[label] > 0
    shared = np.bincount(chosen, weights=has_minor, minlength=unit.max() + 1) > 1

    tied = tied_to_family(person, period, minor, first, second)
    legal = person("is_citizen_or_legal_immigrant", period.this_year)
    has_child = linked_child_count(person, period, minor & ~teen_parent) > 0
    has_brother = np.any(
        [(named >= 0) & has_child[named] for named in (first, second)], axis=0
    )
    as_entered = person.household.any(
        ~tied | ~legal | (teen_parent & has_brother) | shared[home]
    )
    return np.where(as_entered, unit, home)


def with_linked_families(spm_unit, period, parameters):
    """The SPM units, with each family whom parent ids link in one of them.

    ``members.spm_unit`` of the result is each person's unit in it. Sums and counts
    over people follow the families. Variables of the SPM unit itself don't.
    """
    person = spm_unit.members
    home = family_units(person, period, parameters)
    if np.array_equal(home, spm_unit.members_entity_id):
        return spm_unit
    members = Population(person.entity)
    families = GroupPopulation(spm_unit.entity, members)
    for copy, original in ((members, person), (families, spm_unit)):
        copy.simulation = original.simulation
        copy.count = original.count
        copy.ids = original.ids
    size = np.bincount(home, minlength=spm_unit.count)
    position = np.empty_like(home)
    position[np.argsort(home, kind="stable")] = np.arange(home.size) - np.repeat(
        np.cumsum(size) - size, size
    )
    families.members_entity_id = home
    families.members_position = position
    members.spm_unit = EntityToPersonProjector(families)
    return families


def people_in_unit(families, period):
    """How many people each SPM unit has once linked families are together."""
    entered = np.bincount(entered_units(families), minlength=families.count)
    size = families("spm_unit_size", period.this_year)
    return size + families.nb_persons() - entered


def add_units_of_family(families, amount):
    """Add to each SPM unit's amount those of the units its families come from."""
    entered = entered_units(families)
    home = families.members_entity_id
    moved = home != entered
    if not np.any(moved):
        return amount
    to, source = np.unique(np.stack([home[moved], entered[moved]]), axis=1)
    return amount + np.bincount(to, weights=amount[source], minlength=families.count)


def is_payee_by_mark_or_return(person, period, parameters):
    """Whether a mark, the tax unit or age alone makes a person the payee.

    ``fl_tca_is_payee`` finds more students, because their wages count by law. The
    wages of an SSI recipient never do (DCF 2220.0409), so this narrower rule holds
    for a student on SSI whose income still counts. A person under the age limit is
    a payee here only if everybody in the SPM unit is under it.
    """
    year = period.this_year
    age = person("age", year)
    under_limit = ~reached_age_limit(person, period, parameters)
    marked = (
        person("is_parent", year)
        | person("is_mother", year)
        | person("is_father", year)
    )
    heads_family = (
        person("is_tax_unit_head", year)
        & (age >= 18)
        & (person.tax_unit.sum(under_limit) > under_limit)
    )
    oldest = person.get_rank(person.spm_unit, -age) == 0
    all_under_limit = ~person.spm_unit.any(~under_limit)
    return where(
        under_limit,
        all_under_limit & (marked | heads_family | oldest),
        marked | heads_family,
    )


def payment_standard(families, period, parameters, size, no_shelter_cost=False):
    """The payment standard for ``size`` people, by shelter costs.

    A family whom parent ids link between SPM units has the shelter costs of all of
    them. ``no_shelter_cost`` gives the standard without shelter costs in any case.

    Section 414.095(10) sets it by shelter tier. The shelter obligation is the
    responsibility to pay for the cost of housing (rule 65A-4.220(2)(b)). It uses
    pre-subsidy rent to avoid a circular dependency: tanf -> fl_tca -> housing_cost
    -> rent -> housing_assistance -> hud_annual_income -> tanf.
    """
    p = parameters(period).gov.states.fl.dcf.tanf
    year = period.this_year
    simulation = families.simulation
    spm_unit = simulation.populations["spm_unit"]

    # Compare annual cents so prorating never rounds a positive cost
    # down to zero or a cost above the threshold down to the threshold.
    def cents(amount):
        return np.rint(amount.astype(np.float64) * 100)

    # DCF 2420.0339 and 2420.0342. Use gross rent unless the family
    # reports a subsidy or tenant obligation for this specific month.
    # The period checks prevent carryover. Other families keep the -1
    # default, so one family's report cannot override another's rent.
    gross_rent = spm_unit.sum(cents(spm_unit.members("pre_subsidy_rent", year)))
    tenant_rent = gross_rent
    if has_input_for_period(simulation, "fl_tca_housing_subsidy", period):
        subsidy = spm_unit("fl_tca_housing_subsidy", period)
        tenant_rent = where(
            subsidy >= 0, tenant_rent - cents(subsidy) * MONTHS_IN_YEAR, tenant_rent
        )
    # Entered rent is already net of subsidy. Never request calculated
    # rent here, since it depends on housing assistance.
    remaining = gross_rent
    if has_input_for_period(simulation, "rent", year):
        net_rent = spm_unit.sum(cents(spm_unit.members("rent", year)))
        remaining = where(gross_rent == 0, net_rent, gross_rent)
        tenant_rent = where(gross_rent == 0, net_rent, tenant_rent)

    # DCF 2420.0342 uses the obligation for each month. We spread the
    # balance evenly across missing months, allowing a cent per report.
    report_count = 0
    for month in year.get_subperiods(MONTH):
        if has_input_for_period(simulation, "fl_tca_tenant_rent", month):
            amount = spm_unit("fl_tca_tenant_rent", month)
            report_count = report_count + (amount >= 0)
            remaining = remaining - max_(cents(amount), 0)
    if np.any(report_count):
        remaining_months = max_(MONTHS_IN_YEAR - report_count, 1)
        # Keep annual cents. Gross rent only bounds the tenant's share
        # because a subsidy may have covered part of a reported month.
        share = where(
            remaining > report_count, remaining * MONTHS_IN_YEAR / remaining_months, 0
        )
        estimate = where(gross_rent == 0, share, np.minimum(tenant_rent, share))
        tenant_rent = where(report_count > 0, estimate, tenant_rent)
    if has_input_for_period(simulation, "fl_tca_tenant_rent", period):
        rent = spm_unit("fl_tca_tenant_rent", period)
        tenant_rent = where(rent >= 0, cents(rent) * MONTHS_IN_YEAR, tenant_rent)

    # DCF 2420.0340. Interest is part of the mortgage payment.
    # Tenure establishes an obligation without imputing a payment.
    interest = spm_unit.members("home_mortgage_interest", year)
    mortgage = max_(
        cents(spm_unit("mortgage_payments", year)),
        spm_unit.sum(max_(cents(interest), 0)),
    )
    purchased_shelter = max_(tenant_rent, 0) + mortgage
    tenure = spm_unit.household("tenure_type", year)
    unit_tenure = spm_unit("spm_unit_tenure_type", year)
    balance = spm_unit.members.tax_unit("first_home_mortgage_balance", year)
    has_mortgage = (
        (tenure == tenure.possible_values.OWNED_WITH_MORTGAGE)
        | (unit_tenure == unit_tenure.possible_values.OWNER_WITH_MORTGAGE)
        | spm_unit.any(balance > 0)
    )

    # Credits cannot cancel another cost or another member's taxes.
    taxes = cents(spm_unit.members("real_estate_taxes", year))
    dues = cents(spm_unit("homeowners_association_fees", year))
    insurance = cents(spm_unit("homeowners_insurance", year))
    related_housing_costs = (
        spm_unit.sum(max_(taxes, 0)) + max_(dues, 0) + max_(insurance, 0)
    )
    annual_shelter = where(
        (purchased_shelter > 0) | has_mortgage,
        purchased_shelter + related_housing_costs,
        0,
    )
    annual_shelter = add_units_of_family(families, annual_shelter)

    # Cap the size at max in parameter table
    # Appendix A-5 starts at one half. The model tables start at one.
    # An empty group gets no payment.
    capped_size = np.clip(size, 1, p.max_family_size)

    # Determine payment standard based on shelter tier
    threshold = np.floor(p.shelter_cost_threshold * MONTHS_IN_YEAR * 100)
    housed = ~spm_unit.household("is_homeless", year)
    if has_input_for_period(simulation, "fl_tca_shelter_status", period):
        shelter_status = spm_unit("fl_tca_shelter_status", period)
        statuses = shelter_status.possible_values
        housed = where(
            shelter_status == statuses.UNSPECIFIED,
            housed,
            shelter_status == statuses.HOUSED,
        )
    zero_shelter = no_shelter_cost | (housed & (annual_shelter == 0))
    low_shelter = housed & (annual_shelter > 0) & (annual_shelter <= threshold)

    return select(
        [size == 0, zero_shelter, low_shelter],
        [
            0,
            p.payment_standard.zero_shelter[capped_size],
            p.payment_standard.low_shelter[capped_size],
        ],
        default=p.payment_standard.high_shelter[capped_size],
    )


def teen_parent_has_own_group(person, period):
    """Whether a teen parent and her children are a group in the home of her parent.

    The group then gets the standard without shelter costs, "regardless of any
    shelter obligation" (section 414.095(14)(b); rule 65A-4.220(2)(a)). Her own
    parent isn't in it, because of SSI or an SPM unit of their own. A child count or
    a parent id shows the teen parent, who isn't married (DCF 2620.0206.02). With
    another minor child in it, such as her brother or sister, the group is her
    parent's.
    """
    in_unit = person("fl_tca_is_in_filing_unit", period)
    minor_child = person("fl_tca_minor_child", period)
    children = max_(
        linked_child_count(person, period, minor_child),
        person("own_children_in_household", period.this_year),
    )
    teen_parent = in_unit & minor_child & (children > 0)
    teen_parent &= person.marital_unit.nb_persons() < 2
    teen_parent &= can_live_with_own_parent(person, period)
    own_parent_in_group = np.any(
        [possible & in_unit[row] for row, possible in own_parents(person, period)],
        axis=0,
    )
    others = person.spm_unit.sum(in_unit & minor_child & ~teen_parent)
    return person.spm_unit.any(
        teen_parent & ~own_parent_in_group & (others <= children)
    )


def is_linked_teen_parent(person, period, minor_child):
    """Whether ids show a minor child who has a parent and a child of her own at home.

    She and her child are a family of their own, whatever the SPM unit of her parent.
    """
    children = linked_child_count(person, period, minor_child)
    return minor_child & has_parent_at_home(person, period) & (children > 0)


def is_child_in_own_unit(person, period, parameters):
    """Whether a minor child has an SPM unit without an adult and lives with somebody.

    Another SPM unit of the household has an adult, and parent ids didn't put the two
    together (see ``family_units``). The model has one group for each SPM unit then,
    and everybody's income counts. If everybody in the household receives SSI, nobody
    can get a grant (DCF 2220.0409). The month that only a birthday adds doesn't
    count.
    """
    minor_child = person("fl_tca_minor_child", period)
    teen_parent = is_linked_teen_parent(person, period, minor_child)
    adult_in_unit = person.spm_unit.any(~minor_child | teen_parent)
    adult_at_home = person.household.any(~minor_child)
    return (
        minor_child
        & ~adult_in_unit
        & adult_at_home
        & person.household.any(~gets_ssi(person, period))
        & ~reached_age_limit(person, period, parameters)
    )


def young_family_is_split(person, period, parameters, *, residence=False):
    """Whether a child and a parent may have two SPM units, and a parent is under 19.

    ``family_units`` puts a family together if parent ids tie everybody in the
    household. Otherwise the model has one group for each SPM unit. Then the Florida
    formulas apply only the age limits, and everybody's income counts. A child's
    parent is whoever a parent id names. If the ids leave a parent open, anybody can be
    who is at least ``YOUNGEST_PARENT_AGE`` years older, except a relative whom the ids
    show. If everybody in the household receives SSI, nobody can get a grant (DCF
    2220.0409). A filing entry settles membership but not residence.
    """
    split = np.zeros(person.count, dtype=bool)
    if not residence and has_input_for_period(
        person.simulation, "fl_tca_is_in_filing_unit", period
    ):
        return split
    year = period.this_year
    age = person("age", year)
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student
    household = person.household
    unit = person.spm_unit.reference_entity.members_entity_id
    under_limit = ~reached_age_limit(person, period, parameters)
    child = under_limit & ~is_linked_teen_parent(person, period, under_limit)
    youngest = household.min(np.where(child, age, np.inf))
    can_be_young_parent = (age < limit) & (age - youngest >= YOUNGEST_PARENT_AGE)
    rows = np.flatnonzero(
        child
        & (household.max(unit) != household.min(unit))
        & household.any(can_be_young_parent)
        & household.any(~gets_ssi(person, period))
    )
    if not rows.size:
        return split

    first, second = co_resident_parent_indices(person, period)
    # An empty second slot doesn't connect two fully identified families.
    minor = under_limit & (person.marital_unit.nb_persons() < 2)
    tied = tied_to_family(person, period, minor, first, second)
    parent_open = household.any(~tied)[rows] & ((first[rows] < 0) | (second[rows] < 0))
    in_other_unit = np.zeros(rows.size, dtype=bool)
    is_young = np.zeros(rows.size, dtype=bool)
    for member in household_member_indices(person):
        member = member[rows]
        at_home = member >= 0
        named = at_home & ((member == first[rows]) | (member == second[rows]))
        old_enough = at_home & (age[member] - age[rows] >= YOUNGEST_PARENT_AGE)
        possible = named | (
            parent_open & old_enough & ~is_other_relative(first, second, member, rows)
        )
        in_other_unit |= possible & (unit[member] != unit[rows])
        is_young |= possible & old_enough & (age[member] < limit)
    young_parent = split.copy()
    split[rows] = in_other_unit
    young_parent[rows] = is_young
    return household.any(split) & household.any(young_parent)


def is_grown_child(person, period, parameters):
    """Whether an entry shows a child of somebody in the SPM unit past the age limit.

    DCF 2220.0404.01 has the age limits. A parent id or ``is_child_of_tax_head``
    shows the child. Age alone can't tell a grown child from a second parent. A parent
    of a minor child isn't one, even beside their own parent, and neither is somebody
    who qualifies because of pregnancy.
    """
    year = period.this_year
    minor_child = person("fl_tca_minor_child", period)
    unit = person.spm_unit.reference_entity.members_entity_id
    child = person("is_child_of_tax_head", year)
    for row in co_resident_parent_indices(person, period):
        child = child | ((row >= 0) & (unit[row] == unit))
    return (
        child
        & ~minor_child
        & reached_age_limit(person, period, parameters)
        & ~is_parent_of_child_in_spm_unit(person, year, minor_child)
        & ~person("fl_tca_pregnancy_eligible", period)
    )


def is_outside_group(person, period, parameters):
    """Whether a person doesn't count in the size of the group.

    That is everybody whom fl_tca_is_in_filing_unit leaves out. If it leaves nobody
    out because the entries fit two families, everybody's income counts, but an SSI
    recipient (DCF 2220.0409) and a grown child still aren't in the group, whatever
    their SPM unit is. They count only if an entry of fl_tca_is_in_filing_unit says so.
    """
    outside = ~person("fl_tca_is_in_filing_unit", period)
    if has_input_for_period(person.simulation, "fl_tca_is_in_filing_unit", period):
        return outside
    never_in_group = gets_ssi(person, period) | is_grown_child(
        person, period, parameters
    )
    return outside | never_in_group


def own_parents(person, period):
    """Yield the row of each SPM unit member and whether it can be an own parent.

    A parent id shows it. Otherwise anybody can be who is at least
    ``YOUNGEST_PARENT_AGE`` years older, except a person whom an id names as the
    other parent of the person's own child.
    """
    age = person("age", period.this_year)
    first, second = co_resident_parent_indices(person, period)
    both = (first >= 0) & (second >= 0)
    other_parent = np.full(person.count, -1)
    other_parent[first[both]] = second[both]
    other_parent[second[both]] = first[both]
    for row in group_member_indices(person.spm_unit):
        named = (row == first) | (row == second)
        older = (row != other_parent) & (age[row] - age >= YOUNGEST_PARENT_AGE)
        yield row, (row >= 0) & (named | older)


def can_live_with_own_parent(person, period):
    """Whether an id shows a parent at home or ``own_parents`` finds somebody."""
    possible = [possible for _, possible in own_parents(person, period)]
    return has_parent_at_home(person, period) | np.any(possible, axis=0)


def ids_show_sibling(person, period, children):
    """Whether parent ids show that none of ``children`` is the person's own.

    They do when the person has a parent id that names somebody in the household
    and the ids show a relative of each of the children. If a child's ids name
    only somebody else's child, the person can be the other parent.
    """
    return has_parent_at_home(person, period) & ids_show_other_relative(
        person, period, children
    )


def is_other_relative(first, second, people, children):
    """Whether parent ids show each of ``people`` beside a parent of the child.

    ``people`` and ``children`` are rows, -1 for nobody. ``first`` and ``second`` are
    the rows of everybody's parents. That parent must be the person's own child,
    parent, brother or sister, and no id of the child may name the person.
    """

    def parents_of(rows):
        return [np.where(rows >= 0, slot[rows], -1) for slot in (first, second)]

    def named(rows, others):
        return np.any([(a >= 0) & (a == b) for a in rows for b in others], axis=0)

    parents = parents_of(children)
    grandparents = [row for parent in parents for row in parents_of(parent)]
    relative = named(grandparents, [people]) | named(
        parents + grandparents, parents_of(people)
    )
    return relative & ~named(parents, [people])


def ids_show_other_relative(person, period, children):
    """Whether parent ids show a relative beside a parent of each of ``children``.

    Each child in the SPM unit must have a parent id that names somebody else in
    the household, and that parent must be the person's own child, parent,
    brother or sister. Then the person is the child's grandparent, older brother
    or sister, or aunt or uncle. No child's id may name the person.
    """
    first, second = co_resident_parent_indices(person, period)
    if not np.any((first >= 0) | (second >= 0)):
        return np.zeros(person.count, dtype=bool)
    own_row = np.arange(person.count)
    relative_of_all = person.spm_unit.any(children)
    for child in group_member_indices(person.spm_unit):
        is_child = (child >= 0) & children[child]
        relative = is_other_relative(first, second, own_row, child)
        relative_of_all &= ~is_child | relative
    return relative_of_all


def can_be_parent(person, period, children):
    """Whether one of ``children`` can be the person's own, by age and ids."""
    age = person("age", period.this_year)
    youngest = person.spm_unit.min(np.where(children, age, np.inf))
    old_enough = age - youngest >= YOUNGEST_PARENT_AGE
    return old_enough & ~ids_show_sibling(person, period, children)


def head_and_spouse(person, year):
    """The head of each tax return and the head's husband or wife.

    Without entered roles, the model takes a second adult on the return for the
    spouse. Outside the head's marital unit, that can be an unmarried partner.
    """
    head = person("is_tax_unit_head", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    return filer & (head | person.marital_unit.any(head))


def shares_parent(person, year, row):
    """Whether a parent id of each person is also one of the person in ``row``.

    The id can name a parent who lives elsewhere. Mask a ``row`` of -1.
    """
    ids = [person(name, year) for name in ("parent_1_id", "parent_2_id")]
    return np.any([(a != 0) & (a == b[row]) for a in ids for b in ids], axis=0)


def lives_with_no_relative(person, period, minor_child):
    """Minor children whom the entries show living with nobody who is a relative.

    is_related_to_head_or_spouse speaks of the head of the child's own return and
    the head's husband or wife. So it settles the home only if nobody else there
    can be the child's relative or parent. Another person at home who is 18 or
    older, old enough to be the child's parent, or shown as a parent by a child
    count keeps the child eligible. So does anybody of 18 or older with the same
    parent id, and an entry of true for the child's fl_tca_is_in_filing_unit. That
    entry helps a first cousin, whom the federal credits need as unrelated.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    couple = head_and_spouse(person, year)
    first, second = co_resident_parent_indices(person, period)
    has_own_children = person("own_children_in_household", year) > 0
    unrelated = (
        minor_child
        & ~filer
        & ~person("is_related_to_head_or_spouse", year)
        & (first < 0)
        & (second < 0)
        # A count of own children on the return contradicts the entry.
        & ~person.tax_unit.any(filer & has_own_children)
    )
    if has_input_for_period(person.simulation, "fl_tca_is_in_filing_unit", period):
        unrelated &= ~person("fl_tca_is_in_filing_unit", period)
    if not unrelated.any():
        return unrelated
    age = person("age", year)
    of_age = each_age_in_month(person, period) >= 18
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    own = np.arange(person.count)
    beside_filer = np.zeros(person.count, dtype=bool)
    possible_relative = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = (member >= 0) & (member != own)
        on_return = other & couple[member] & (tax_unit[member] == tax_unit)
        older = age[member] - age >= YOUNGEST_PARENT_AGE
        beside_filer |= on_return
        possible_relative |= (
            other & ~on_return & (of_age[member] | older | has_own_children[member])
        )
        possible_relative |= (
            other & of_age[member] & shares_parent(person, year, member)
        )
    return unrelated & beside_filer & ~possible_relative


def can_care_for_child(person, period, parameters, minor_child, unrelated):
    """Whether another minor child in the SPM unit can live with each person.

    That takes a parent or an adult relative (section 414.0252(11)). A parent id of
    the child or a count of own children shows a parent, and anybody old enough can be
    one. A minor child of 18 in high school is an adult. Beside a younger child who
    isn't married, such a student counts as a relative unless an entry says otherwise:
    is_related_to_head_or_spouse is false for one of the two, or one of them is an
    unmarried partner of the household head or on a return of that partner without
    another adult. A parent id that both share shows a relative in any case.
    """
    year = period.this_year
    shown_parent = (person("own_children_in_household", year) > 0) & (
        person.spm_unit.sum(minor_child) > minor_child
    )
    adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    of_age = each_age_in_month(person, period) >= adult_age
    # Section 414.0252(8): a minor child isn't married.
    child = minor_child & ~of_age & (person.marital_unit.nb_persons() < 2)
    partner = person("is_unmarried_partner_of_household_head", year)
    related = person("is_related_to_head_or_spouse", year) & ~partner
    # The partner's own return, if no other adult is on it.
    partner_return = person.tax_unit.any(partner) & ~person.tax_unit.any(
        of_age & ~partner
    )
    related &= ~partner_return
    relative = related & person.spm_unit.any(child & related)
    first, second = co_resident_parent_indices(person, period)
    own = np.arange(person.count)
    for row in group_member_indices(person.spm_unit):
        names = (first[row] == own) | (second[row] == own)
        shown_parent |= (row >= 0) & minor_child[row] & names
        relative |= (row >= 0) & child[row] & shares_parent(person, year, row)
    return (
        can_be_parent(person, period, minor_child & ~unrelated)
        | shown_parent
        | (of_age & relative)
    )


def is_unrelated_child(person, period, parameters):
    """Whether a child under 18 has no place in the group of this home.

    The child lives with no relative (section 414.095(2)(a)4), no other child can
    live with this one, and no pregnancy qualifies this one. A student of 18 stays,
    because the entries can leave open who takes care of another child.
    """
    minor_child = person("fl_tca_minor_child", period)
    unrelated = lives_with_no_relative(person, period, minor_child)
    adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    return (
        unrelated
        & (each_age_in_month(person, period) < adult_age)
        & ~can_care_for_child(person, period, parameters, minor_child, unrelated)
        & ~person("fl_tca_pregnancy_eligible", period)
    )


def lives_with_own_parent(person, period, years_older):
    """Whether the entries show an older child who lives with a parent.

    They do when a parent id names somebody in the household, or when the
    person is a dependent on a tax return with a minor child and the filer is at
    least ``years_older`` than the person. A filer who isn't can be a partner.
    Without either, nothing tells an older child from a parent or partner.
    """
    year = period.this_year
    age = person("age", year)
    filer_age = person.tax_unit.max(person("is_tax_unit_head", year) * age)
    claimed = (
        person("is_tax_unit_dependent", year)
        & person.tax_unit.any(person("fl_tca_minor_child", period))
        & (filer_age - age >= years_older)
    )
    return has_parent_at_home(person, period) | claimed


def birthday_month_is_in_doubt(person, period, parameters, in_unit):
    """Whether a month that only a birthday adds can fit two families.

    A child counts through the month of the birthday (rule 65A-4.207(2)). If nobody
    else is a minor child, and an SSI recipient is still ``in_unit`` or one of several
    adults there whom no minor child's id names, the entries don't show who is in the
    child's family. Then the grant for a pregnancy stays as it is without the child.
    If fl_tca_is_in_filing_unit is entered, it says who is in the family. A person without
    an entry is then outside, so nobody is left to ask about.
    """
    if has_input_for_period(person.simulation, "fl_tca_is_in_filing_unit", period):
        return np.zeros(person.count, dtype=bool)
    spm_unit = person.spm_unit
    minor_child = person("fl_tca_minor_child", period)
    adult = in_unit & ~minor_child
    unnamed = (
        adult
        & (linked_child_count(person, period, minor_child) == 0)
        & ~person("fl_tca_pregnancy_eligible", period)
    )
    fits_two_families = spm_unit.any(in_unit & gets_ssi(person, period)) | (
        (spm_unit.sum(adult) > 1) & spm_unit.any(unnamed)
    )
    before_birthday = minor_child & ~reached_age_limit(person, period, parameters)
    return fits_two_families & ~spm_unit.any(before_birthday)


def can_be_sibling_of_student_parent(person, period, parameters):
    """Whether the only adult beside a student parent decides the grant.

    A minor child in high school can be the parent of a smaller child on SSI. Then
    the only adult, who is less than ``YOUNGEST_PARENT_AGE`` years older, can be the
    other parent or the student's brother or sister. Nobody names or marks the adult.
    The model asks that only if the income of the child on SSI, and the support for
    that child, is at least what the people on SSI would add to the payment standard.
    Then all income counts, which can be nearer to the right grant: a student parent
    who lives with a relative gets the standard without shelter costs (rule
    65A-4.220(2)(a)). With less, the model takes the adult for the other parent and
    leaves that income out.
    """
    spm_unit = person.spm_unit
    age = person("age", period.this_year)
    minor_child = person("fl_tca_minor_child", period)
    receives_ssi = gets_ssi(person, period)
    student_parent = (
        minor_child
        & person("fl_tca_is_full_time_high_school_student", period)
        & can_be_parent(person, period, minor_child)
    )
    student_age = spm_unit.max(np.where(student_parent, age, -np.inf))
    adult = (
        ~minor_child
        & (spm_unit.sum(~minor_child) == 1)
        & ~person("is_parent", period.this_year)
        & (linked_child_count(person, period, minor_child) == 0)
        & (age - student_age < YOUNGEST_PARENT_AGE)
    )

    # Income on a child is the child's own. Support on a payee is for the child on SSI
    # if there is no other child.
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    income = sum_monthly_averages(person, period, "tanf_gross_unearned_income", sources)
    support = monthly_average(person, "child_support_received", period)
    child = minor_child & ~person("fl_tca_is_payee", period)
    only_ssi_children = ~spm_unit.any(child & ~receives_ssi)
    ssi_child_income = spm_unit.sum(
        where(child, income * receives_ssi, support * only_ssi_children)
    )
    group = spm_unit.reference_entity
    size = group.nb_persons()
    others = max_(size - group.sum(receives_ssi).astype(int), 1)
    standard = group.project(payment_standard(group, period, parameters, size))
    left = group.project(payment_standard(group, period, parameters, others))
    return (
        spm_unit.any(adult)
        & spm_unit.any(child & receives_ssi)
        & (ssi_child_income >= standard - left)
    )


def entries_fit_other_families(
    person,
    period,
    parameters,
    minor_child,
    student,
    receives_ssi,
    leaves,
    unearned,
    earned,
    only_birthday_month,
):
    """Whether the entries also fit a family that ``leaves`` is wrong for.

    ``student`` is a full-time high school student of 19, and ``leaves`` are the
    people whom the entries seem to show outside the group. ``unearned`` and
    ``earned`` is the income that counts if nobody leaves. If only the month of a
    birthday makes anybody a minor child (``only_birthday_month``), an adult who may
    not be a parent matters as soon as anybody has income or no minor child stays.
    The entries fit more than one family in five cases:

    - Child support is entered on somebody who can receive it for others, and it
      can be for a child who stays and for a child who leaves. A grown parent who
      lives with a parent of their own can be such a child, and so can a grown
      child of the person who has the entry, and a minor parent on SSI.
    - An adult who stays may be neither a parent nor the only caretaker, and the
      adult or somebody who leaves has income, or the adult is pregnant. So may an
      adult whom no id names if a pregnant parent on SSI leaves in a month that only
      a birthday adds. The only adult beside a student parent can be the student's
      brother or sister.
    - Somebody who can be a parent has a benefit that can be for a minor child, and
      the person or a minor child receives SSI.
    - A minor child in high school has wages that don't count, and can be the
      parent of a smaller child. So can a student of 19 beside somebody who leaves
      with income.
    - The minor children can belong to two families, and the model has one group
      for an SPM unit.
    """
    year = period.this_year
    spm_unit = person.spm_unit
    age = person("age", year)
    is_parent = person("is_parent", year)
    stays = ~leaves
    legal = person("is_citizen_or_legal_immigrant", year)
    named = linked_child_count(person, period, minor_child) > 0
    can_have_child = can_be_parent(person, period, minor_child)
    income = unearned + earned

    # Support. A student of 19 who stays can be a child or a parent.
    support = person("child_support_received", year) > 0
    child = (minor_child | student) & ~person("fl_tca_is_payee", period)
    child_stays = child & stays
    child_leaves = child & (leaves | ~minor_child)
    # A student of 19 on SSI who files a child's return is a payee and a grown child.
    grown_child = leaves & ~minor_child & ~child
    grown_child &= spm_unit.max(age) - age >= YOUNGEST_PARENT_AGE
    # A court can order support past 18 for a person whose incapacity began before
    # (section 743.07(2)). A grown child without SSI is taken to have none.
    own_support = ~is_parent & np.where(
        minor_child,
        ~can_have_child,
        ids_show_sibling(person, period, minor_child) & (student | receives_ssi),
    )
    # Support past 18 can be for a grown parent (section 743.07(2)), and for that
    # parent's own child, whoever receives it. Another parent whom a minor child's
    # id names isn't the grown parent's own parent.
    oldest_other = spm_unit.max(np.where(named, -np.inf, age))
    grown_parent = ~minor_child & is_parent
    grown_parent &= has_parent_at_home(person, period) | (
        oldest_other - age >= YOUNGEST_PARENT_AGE
    )
    parent_stays = grown_parent & stays
    for_one_who_stays = (
        (spm_unit.sum(child_stays) > child_stays)
        | (child_stays & ~is_parent)
        | (spm_unit.sum(parent_stays) > parent_stays)
    )
    # Support on a parent can be for a grown child whom parent ids show. Support on
    # a minor parent on SSI can be her own.
    sibling_leaves = leaves & ~minor_child & ~student & ~receives_ssi
    for_one_who_leaves = (
        (spm_unit.sum(child_leaves) > child_leaves)
        | ((child_leaves | grown_child) & ~is_parent)
        | (child_leaves & receives_ssi)
        | spm_unit.any(grown_parent & receives_ssi)
        | (linked_child_count(person, period, sibling_leaves) > 0)
    )
    unclear_support = support & ~own_support & for_one_who_stays & for_one_who_leaves

    # Adults. A child count can mean a grown child if one lives in the home.
    # Two adults of similar age on one tax return are taken for the parents if
    # nobody is marked. If somebody leaves, that takes two more things: no adult
    # has income other than wages and support, and nobody on SSI has any but
    # support.
    adult = ~minor_child & (stays | receives_ssi)
    youngest = spm_unit.min(np.where(adult, age, np.inf))
    counts_minors = is_parent & (age - youngest < YOUNGEST_PARENT_AGE)
    # The model never pairs a full-time student by default (see fl_tca_minor_child).
    married = (person.marital_unit.nb_persons() == 2) & person(
        "is_full_time_student", year
    )
    possible = adult & (can_have_child | named) & ~married
    oldest_possible = spm_unit.max(np.where(possible, age, -np.inf))
    youngest_possible = spm_unit.min(np.where(possible, age, np.inf))
    similar_age = (oldest_possible - age < YOUNGEST_PARENT_AGE) & (
        age - youngest_possible < YOUNGEST_PARENT_AGE
    )
    nobody_marked = ~spm_unit.any(adult & is_parent)
    one_return = person.tax_unit.sum(possible) == spm_unit.sum(possible)
    other_income = where(receives_ssi, income, unearned) - monthly_average(
        person, "child_support_received", period
    )
    has_other_income = (adult | receives_ssi) & (np.round(other_income, 2) != 0)
    unclear_couple = spm_unit.any(leaves) & spm_unit.any(has_other_income)
    are_couple = nobody_marked & similar_age & one_return & ~unclear_couple
    taken_for_parent = possible & ((spm_unit.sum(possible) == 1) | are_couple)
    shown = named | counts_minors | married | (spm_unit.sum(adult) == 1)
    unclear_adult = adult & stays & ~shown & ~taken_for_parent
    changes_income = spm_unit.any((leaves & (income != 0)) | support)
    may_not_belong = unclear_adult | (stays & ~legal)
    unclear = may_not_belong & (
        (income != 0) | changes_income | person("fl_tca_pregnancy_eligible", period)
    )
    no_child_stays = ~spm_unit.any(minor_child & stays)
    unclear |= only_birthday_month & (
        (spm_unit.any(may_not_belong) & spm_unit.any(income != 0))
        | (no_child_stays & (spm_unit.sum(adult) > 1))
    )
    # If only a birthday makes anybody a minor child, and a pregnant parent leaves
    # because of SSI, the grant would be for the child and an adult who stays.
    before_birthday = minor_child & ~reached_age_limit(person, period, parameters)
    pregnant_parent_leaves = (
        person("fl_tca_pregnancy_eligible", period) & receives_ssi & can_have_child
    )
    unclear |= (
        ~minor_child
        & stays
        & ~named
        & spm_unit.any(pregnant_parent_leaves)
        & ~spm_unit.any(before_birthday)
    )

    # Benefits. They belong to the person they are for (DCF 1820.0903). Social
    # Security for disability or retirement is the adult's own. A benefit matters only
    # if the list of TANF sources counts it, which leaves out railroad benefits. The
    # model stores amounts in 32 bits, so the difference is rounded.
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    names = ["survivor_benefits", "veterans_benefits", "railroad_benefits"]
    benefit = add(person, year, [name for name in names if name in sources])
    benefit = benefit + np.round(
        person("social_security", year)
        - person("social_security_disability", year)
        - person("social_security_retirement", year)
    )
    oldest = spm_unit.max(np.where(minor_child, -np.inf, age))
    same_generation = ~minor_child & (oldest - age < YOUNGEST_PARENT_AGE)
    only_adult = same_generation & (spm_unit.sum(same_generation) == 1)
    child_on_ssi = spm_unit.any(minor_child & receives_ssi)
    unclear_benefit = (benefit > 0) & (
        (receives_ssi & only_adult) | (can_have_child & (receives_ssi | child_on_ssi))
    )

    # Wages of a student who isn't a payee. They count if the student is a parent. For a
    # student of 19 who stays, that matters if income leaves with somebody else.
    unclear_wages = (
        minor_child
        & person("fl_tca_is_full_time_high_school_student", period)
        & ~person("fl_tca_is_payee", period)
        & (person("fl_tca_monthly_earned_income", period) != 0)
        & can_have_child
        & ~has_parent_at_home(person, period)
        & spm_unit.any(leaves)
    )
    unclear_wages |= (
        student
        & stays
        & ~person("fl_tca_is_payee", period)
        & (person("fl_tca_monthly_earned_income", period) != 0)
        & (can_have_child | married)
        & spm_unit.any(leaves)
        & changes_income
    )

    # Families. A minor parent and her child are in one family with her parent.
    first, second = co_resident_parent_indices(person, period)
    minor_parent = ((first >= 0) & minor_child[first]) | (
        (second >= 0) & minor_child[second]
    )
    first_generation = minor_child & ~minor_parent
    children = spm_unit.sum(first_generation)
    linked = spm_unit.max(linked_child_count(person, period, first_generation))
    counted = person("own_children_in_household", year)
    one_family = (linked == children) | spm_unit.any(
        adult & counts_minors & (counted >= children)
    )
    with_parent = spm_unit.sum(first_generation & has_parent_at_home(person, period))
    generations = oldest_possible - youngest_possible >= YOUNGEST_PARENT_AGE
    two_families = (children > 1) & ~one_family & (generations | (with_parent > linked))

    return (
        spm_unit.any(minor_child)
        & spm_unit.any(stays & legal)
        & (
            spm_unit.any(unclear_support | unclear | unclear_benefit | unclear_wages)
            | two_families
            | can_be_sibling_of_student_parent(person, period, parameters)
        )
    )
