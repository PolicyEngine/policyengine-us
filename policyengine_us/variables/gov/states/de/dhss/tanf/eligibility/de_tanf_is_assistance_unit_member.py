from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# These gaps in age stand in for a relationship that wasn't entered. They aren't
# rules of the manual. The first is for a person who could be a grown child's
# parent.
PARENT_AGE_GAP = 12
# The second is for a grown child who could be a small child's parent. In 2024,
# 1,727 of the 3,628,934 births in the United States were to mothers under 15:
# https://www.cdc.gov/nchs/data/nvsr/nvsr75/nvsr75-02.pdf#page=18
OWN_CHILD_AGE_GAP = 15


def family_ties(person, period, age):
    """What the entries and the ages show about each person's place in the family.

    The first result is whether somebody in the family could be the person's
    own child. True when somebody is at least 15 years younger (12 when
    nobody is 15 years older than the potential parent), unless the
    entries show that the two are siblings or name both parents of the younger
    one. Two people are siblings when they share a parent id, or when somebody
    at least 12 years older than both has an own_children_in_household that
    covers everybody at least 12 years younger than that person.

    The second is whether the entries show that the person is somebody's child:
    a parent id names a member of the family, such an own_children_in_household
    covers the person, or the person is on the tax return of a head or spouse in
    the family who is at least 12 years older. Everybody on a return who is
    neither its head nor married is a dependent. An entered unmarried partner
    of the head doesn't count as a child here.

    The third is whether the person shares a marital unit with their own parent.
    Without entered marital units, the model can pair a parent with a child of
    19 or older on the same return.
    """
    year = period.this_year
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    named_1, named_2 = co_resident_parent_indices(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    is_head = person("is_tax_unit_head", year)
    files = is_head | person("is_tax_unit_spouse", year)
    is_partner = person("is_unmarried_partner_of_household_head", year)
    may_be_claimed = ~is_head & ~is_partner
    members = list(group_member_indices(person.spm_unit))
    # If neither generation is 15 years apart, the age gaps alone
    # can't distinguish a young parent from an older sibling.
    gap = where(
        person.spm_unit.max(age) - age < OWN_CHILD_AGE_GAP,
        PARENT_AGE_GAP,
        OWN_CHILD_AGE_GAP,
    )
    younger = sum(
        (other >= 0) & (age - age[other] >= PARENT_AGE_GAP) for other in members
    )
    counts_all = person("own_children_in_household", year) >= younger
    may_be_parent = np.zeros(person.count, dtype=bool)
    counted_as_child = np.zeros(person.count, dtype=bool)
    shown_as_child = np.zeros(person.count, dtype=bool)
    paired_with_parent = np.zeros(person.count, dtype=bool)
    for other in members:
        shares_parent = (
            (parent_1 != 0)
            & ((parent_1 == parent_1[other]) | (parent_1 == parent_2[other]))
        ) | (
            (parent_2 != 0)
            & ((parent_2 == parent_1[other]) | (parent_2 == parent_2[other]))
        )
        parent_missing = (parent_1[other] == 0) | (parent_2[other] == 0)
        may_be_parent |= (
            (other >= 0) & (age - age[other] >= gap) & parent_missing & ~shares_parent
        )
        is_older = (other >= 0) & (age[other] - age >= PARENT_AGE_GAP)
        counts_person = is_older & counts_all[other]
        counted_as_child |= counts_person
        is_parent = counts_person | (
            (other >= 0) & ((other == named_1) | (other == named_2))
        )
        claims_person = (
            is_older & files[other] & (tax_unit[other] == tax_unit) & may_be_claimed
        )
        shown_as_child |= is_parent | claims_person
        paired_with_parent |= is_parent & (marital_unit[other] == marital_unit)
    return may_be_parent & ~counted_as_child, shown_as_child, paired_with_parent


def on_ssi(person, period):
    """Who gets SSI. Reported receipt counts too, for people whose SSI the model
    puts at zero.
    """
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def child_on_ssi(person, period):
    """A child whose own income never counts, whoever is in the unit (DSSM 4006(4))."""
    return on_ssi(person, period) & person("de_tanf_is_dependent_child", period)


def unit_places(person, period, parameters):
    """Who is outside the assistance unit, and whose place the entries leave open.

    The first result identifies people outside the unit, including SSI recipients
    and grown children. Beside a parent on SSI, when both parent ids are known
    for each child, an unmarried partner who parents only a grown child is out.

    The second is whose place is open. An adult's place is open when the family
    has another adult and nothing shows this one as a parent of somebody in the
    home, as the spouse of somebody less than 12 years older or younger, or as a
    woman whose baby is due. The person can be the child's other parent or
    somebody whom DSSM 3028.1 leaves out, such as a partner, an aunt or a grown
    child. When the only child gets SSI, a second adult leaves a place open
    unless both parent ids identify just one unmarried parent at home (DSSM
    3028.2(6)). With another child in the unit, an open place alone cannot
    bring a child on SSI back into the unit.

    The third is which open places can turn the result around when there is
    income. Without a child in the unit, it is every open place. Beside a grown child
    who is left out, it is that of a person of 19 or older whose parent could be in
    the family, and that of an adult who isn't a parent because every child has
    two parent ids that name others.

    The fourth identifies grown children without SSI. When one has income,
    leaving them out while counting an unrelated adult can create a grant.
    """
    year = period.this_year
    unit = person.spm_unit
    # DSSM 3028.1: a member must be "otherwise eligible", and SSI recipients
    # aren't.
    receives_ssi = on_ssi(person, period)
    # DSSM 3028.1 includes siblings under 18. DSSM 3027.1 adds a full-time
    # student of 18 who will graduate before 19.
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age_in_month", period)
    student = person("is_in_secondary_school", year) & person(
        "de_tanf_meets_student_rule", period
    )
    is_18 = (age >= limit.non_student) & (age < limit.student)
    # The rule is the same for older children. A person of 19 or older can
    # also be a partner or another relative, so the entries must show that
    # they are a child of the family.
    may_be_parent, shown_as_child, paired_with_parent = family_ties(person, period, age)
    is_older_child = (age >= limit.student) & shown_as_child
    # DSSM 3028.1 and 3028.2 include the child's parents, a parent's spouse
    # and a woman whose baby is due.
    is_parent = person("is_parent", year)
    is_married = person.marital_unit.nb_persons() == 2
    p = parameters(period).gov.states.de.dhss.tanf.eligibility
    due_soon = person("is_pregnant", year) & (
        person("current_pregnancy_month", period) >= p.pregnancy_month
    )
    stays = is_parent | (is_married & ~paired_with_parent) | due_soon
    # Without somebody old enough to be the parent, the 18-year-old can be
    # the other parent of a young couple, or the caretaker relative (DSSM
    # 3028.2).
    has_older_relative = unit.max(age) - age >= PARENT_AGE_GAP
    # A grown child can also be the parent of a small child. DSSM 3028.1
    # then puts them in the unit and budgets their income.
    grown_child = (
        ((is_18 & ~student) | is_older_child)
        & ~stays
        & has_older_relative
        & ~may_be_parent
    )
    left_out = receives_ssi | grown_child

    is_adult = (age >= limit.non_student) & ~student
    has_another_adult = unit.sum(is_adult & ~grown_child) > 1
    has_child = unit.any(~is_adult & ~receives_ssi)
    couple = person.marital_unit
    is_spouse = is_married & (couple.max(age) - couple.min(age) < PARENT_AGE_GAP)
    settled = (is_parent | is_spouse | due_soon) & has_child
    is_open = is_adult & ~left_out & has_another_adult & ~settled
    beside_grown_child = unit.any(grown_child & ~receives_ssi)
    could_be_grown_child = (age >= limit.student) & has_older_relative
    has_both_ids = (person("parent_1_id", year) != 0) & (
        person("parent_2_id", year) != 0
    )
    is_no_parent = ~unit.any(~is_adult & ~has_both_ids)
    # DSSM 3028.1: an unrelated adult isn't a second caretaker when
    # the child's own parent receives SSI and both parents are known.
    # Only a child who stays in the unit makes an adult its parent.
    stays_in = ~is_adult & ~receives_ssi
    is_parent_here = linked_child_count(person, year, stays_in) > 0
    unrelated = (
        is_adult
        & ~left_out
        & has_another_adult
        & is_no_parent
        & has_child
        & ~is_parent_here
        & ~is_married
        & ~due_soon
        & unit.any(receives_ssi & is_parent)
    )
    left_out |= unrelated
    is_open &= ~unrelated
    # DSSM 3028.2(6): with an only child on SSI, one caretaker gets TANF. Two
    # parent ids that name one unmarried adult here settle who that is.
    named = is_adult & ~left_out & (linked_child_count(person, year, ~is_adult) > 0)
    one_caretaker = (
        ~has_child
        & unit.any(~is_adult)
        & is_no_parent
        & ~unit.any(due_soon)
        & (unit.sum(named) == 1)
        & ~unit.any(named & is_married)
    )
    left_out |= one_caretaker & is_adult & ~named
    is_open &= ~one_caretaker
    may_mislead = is_open & (
        ~has_child | ((could_be_grown_child | is_no_parent) & beside_grown_child)
    )
    return left_out, is_open, may_mislead, grown_child & ~receives_ssi


def own_total(person, name, period, parameters):
    """Each person's own entered total, or the sum of the sources.

    Once one family enters a total, Core gives zero to everybody else
    (PolicyEngine/policyengine-core#810).
    """
    total = person(name, period)
    if not has_input_for_period(person.simulation, name, period):
        return total
    entered = reported(person, name, period)
    # Before the first modeled grant, the totals stay as Core gives them. The
    # lists of sources have no values before July 2010.
    if entered.all() or period.start < (2011, 10, 1):
        return total
    p = parameters(period).gov.hhs.tanf.cash.income.sources
    sources = p.earned if name == "tanf_gross_earned_income" else p.unearned
    return where(entered, total, add(person, period, sources))


def has_tanf_income(person, period, parameters):
    earned = own_total(person, "tanf_gross_earned_income", period, parameters)
    unearned = own_total(person, "tanf_gross_unearned_income", period, parameters)
    return earned + unearned > 0


def calculated_member(person, period, parameters):
    """Who counts as a member when nobody enters it."""
    # That file reads this one, so the import can't stand at the top.
    from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
        effective_month,
    )

    # The first modeled grant is for October 2011. Before that month, everybody
    # counts as a member, so that a run for 2011 can read the earlier months.
    if period.start < (2011, 10, 1):
        return np.ones(person.count, dtype=bool)
    left_out, is_open, may_mislead, grown_child = unit_places(
        person, period, parameters
    )
    unit = person.spm_unit
    # Without income of these people, a smaller unit can only bring the grant
    # closer to the manual's amount. With it, the result can also be farther
    # away than when everybody counts. So everybody counts until an entry
    # settles the open place. The income of a child on SSI never counts, so it
    # doesn't matter here.
    has_income = (
        has_tanf_income(person, period, parameters)
        & (left_out | may_mislead)
        & ~child_on_ssi(person, period)
    )
    # The months of the disregard don't start again in this family either. Month 1
    # says no more than a blank: everybody with recorded receipt has at least that.
    has_month = effective_month(person, period, parameters) > 1
    everybody_counts = (unit.any(may_mislead) & unit.any(has_income)) | (
        unit.any(is_open) & unit.any(has_month | (grown_child & has_income))
    )
    # DSSM 4004.2(4) uses care as paid. Charges before subsidies can't
    # allocate a smaller family payment between members and nonmembers.
    shared_payment = np.zeros(person.count, dtype=bool)
    year = period.this_year
    if has_input_for_period(person.simulation, "pre_subsidy_childcare_expenses", year):
        charges = person("pre_subsidy_childcare_expenses", year)
        shared = unit.any(left_out & (charges > 0)) & unit.any(
            ~left_out & (charges > 0)
        )
        # The model works out payments from 2015. Before that, only an entered
        # payment can be below the charges.
        has_payment = period.start >= (2015, 1, 1) or has_input_for_period(
            person.simulation, "childcare_expenses", year
        )
        if has_payment and np.any(shared):
            paid = unit("childcare_expenses", year)
            shared_payment = (
                shared & (paid > 0) & (np.round(unit.sum(charges) - paid, 2) > 0)
            )
    # DSSM 3028.1: SSI keeps a child out also while an adult's place is open.
    # With no other child, the limits for everybody stay until an entry settles it.
    has_other_child = unit.any(
        person("de_tanf_is_dependent_child", period) & ~on_ssi(person, period)
    )
    stays_out = child_on_ssi(person, period) & has_other_child
    return ~left_out | shared_payment | (everybody_counts & ~stays_out)


def entered_or_calculated(population, variable, period, parameters, calculated):
    """The entered answer to a yes-or-no question, or the calculated one.

    Once somebody in a run enters a value for a month, Core gives everybody else
    the variable's default for that month (PolicyEngine/policyengine-core#810).
    The default is -1, so whoever has no entry keeps the calculated answer.
    """
    value = population(variable, period)
    # Outside Delaware the value is always the default.
    state = population.household("state_code", period.this_year)
    not_entered = (value < 0) & (state == StateCode.DE)
    if not not_entered.any():
        return value > 0
    return where(not_entered, calculated(population, period, parameters), value > 0)


def is_unit_member(person, period, parameters):
    return entered_or_calculated(
        person,
        "de_tanf_is_assistance_unit_member",
        period,
        parameters,
        calculated_member,
    )


def unearned_income_counts(person, period, parameters):
    """The members, without a child on SSI when everybody counts as a member."""
    is_member = is_unit_member(person, period, parameters)
    # Before the first modeled grant, everybody's income counts.
    if period.start < (2011, 10, 1):
        return is_member
    return is_member & ~child_on_ssi(person, period)


def counted_child_support(person, period, is_member):
    """Each person's child support that counts for the unit.

    DSSM 4005.1 counts support above the first $50. The support is for a child, so
    it also counts when an adult on SSI receives it for a child in the unit. DSSM
    4006(4) leaves out only the SSI recipient's own income. Enter the support for
    the child to show whose it is.
    """
    support = person("child_support_received", period)
    # Before the first modeled grant, everybody counts as a member.
    if period.start < (2011, 10, 1):
        return support * is_member
    receives_ssi = on_ssi(person, period)
    is_child = person("de_tanf_is_dependent_child", period)
    has_child = person.spm_unit.any(is_child & is_member)
    return support * (is_member | (receives_ssi & ~is_child & has_child))


class de_tanf_is_assistance_unit_member(Variable):
    value_type = int
    entity = Person
    label = "Delaware TANF assistance unit member"
    documentation = (
        "Enter 1 or true for a member, and 0 or false for somebody outside the "
        "unit. The default, -1, means that nobody entered it, and then the "
        "model works it out, also when another family in the run has an entry. "
        "It is 0 for a person who gets SSI, and for a grown child: a child of 18 "
        "who doesn't meet the student rule, or a child of 19 or older. A person "
        "of 19 or older counts as a grown child only when the entries show it: "
        "they are a dependent on the tax return of a head or spouse in the "
        "family who is at least 12 years older, a parent id names a member of "
        "the family, or an own_children_in_household of the parent counts them. "
        "A grown child stays in as a parent, a spouse or a woman whose baby is "
        "due, and also when nobody in the family is at least 12 years older. "
        "Somebody of 18 or older also stays in when a child at least 15 years "
        "younger could be their own. For a brother or sister of that child, "
        "enter the same parent id for both of them, or an "
        "own_children_in_household of the parent that counts both. A parent who "
        "is less than 15 years older than the child may need an entry: the child's "
        "parent id, or an own_children_in_household of the parent. Beside a "
        "parent on SSI, when both parents of each child are identified, an "
        "unmarried partner outside the pregnancy exception counts only as a "
        "parent of a child in the unit. Parenting only a grown child doesn't "
        "qualify. Enter is_unmarried_partner_of_household_head for a partner "
        "on the same tax return. When the only child gets SSI, a second adult "
        "leaves a place open unless both parent ids identify just one unmarried "
        "parent at home. Then that parent alone counts. An open place (see "
        "de_tanf_unit_is_unsettled) can bring excluded people back into the "
        "unit, except a child on SSI when another child is in the unit. An "
        "indivisible care payment can still make everybody count. A child on "
        "SSI never contributes income."
    )
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.DE
    # DSSM 3028.1 and 3028.2
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
    )

    def formula(person, period, parameters):
        return calculated_member(person, period, parameters)
