from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    has_parent_ids,
    linked_child_count,
)

# Without parent ids, ages show who can be a parent. This infers a relationship. It
# isn't a rule of the program.
MIN_YEARS_BETWEEN_PARENT_AND_CHILD = 15


# The formulas of the next three variables need the results of the functions that ask
# here. So only an entry counts, and without one it is nobody. Each entry says that some
# child at home has a parent elsewhere.
def entered_stepparent(person, period):
    """Who is entered as a stepparent."""
    if has_input_for_period(person.simulation, "nd_tanf_is_stepparent", period):
        return person("nd_tanf_is_stepparent", period)
    return person.filled_array(False)


def entered_left_out_child(person, period):
    """Who is entered as a child left out of the household."""
    if has_input_for_period(person.simulation, "nd_tanf_is_left_out_child", period):
        return person("nd_tanf_is_left_out_child", period)
    return person.filled_array(False)


def gets_support_in_year(person, year):
    """Who gets child support in any month of the year. One payment shows a parent
    elsewhere for the whole year, although it counts as income only in its month."""
    # A monthly entry in another home sets the months here to zero. The yearly
    # entry still shows the support.
    received = person("child_support_received", year) > 0
    for month in year.get_subperiods(MONTH):
        received = received | (person("nd_tanf_child_support_received", month) > 0)
    return received


def names_entered_stepparent(person, period, first, second, able):
    """Stepchildren and the children identified as shared by the two counts."""
    step = entered_stepparent(person, period)
    if not np.any(step):
        return step, step
    child = person("is_person_demographic_tanf_eligible", period) & ~person(
        "nd_tanf_is_caretaker", period
    )
    parent = where(step[first], second, first)
    spouse = where(step[first], first, second)
    left_out = entered_left_out_child(person, period)
    # An unlinked sibling can be the stepchild. Keep the two ids in force
    # unless the entry already identifies that sibling as a child of both.
    unlinked = child & ~has_parent_ids(person, period.this_year) & ~left_out
    matches = (
        child
        & (parent >= 0)
        & (spouse >= 0)
        & ~step[parent]
        & step[spouse]
        & ~left_out
        & ~person.household.any(unlinked)
    )
    # A sibling naming just this parent of the pair distinguishes a stepchild
    # from the couple's child in common.
    for sibling in household_member_indices(person):
        a, b = first[sibling], second[sibling]
        same_parent = (a == parent) | (b == parent)
        matches &= ~(
            (sibling >= 0)
            & child[sibling]
            & same_parent
            & (a != spouse)
            & (b != spouse)
        )
    year = period.this_year
    own = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    use_counts = (
        matches
        & (own[spouse] > 0)
        & (own[spouse] < own[parent])
        & (own[parent] == linked[parent])
        & ~person.household.any(left_out)
        & able[parent]
        & able[spouse]
    )
    if not np.any(use_counts):
        return matches, person.filled_array(False)

    # Count grown children too. A possible unlinked child or a child of
    # the spouse alone could account for the spouse's count instead.
    age = person("age", year)
    ids = person("person_id", year)
    missing = ~has_parent_ids(person, year)
    supported = gets_support_in_year(person, year)
    available = np.zeros(person.count, dtype=int)
    younger = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        a, b = first[member], second[member]
        names_spouse = (member >= 0) & ((a == spouse) | (b == spouse))
        names_parent = (a == parent) | (b == parent)
        possible_child = (
            (member >= 0)
            & (member != parent)
            & missing[member]
            & (age[spouse] - age[member] >= MIN_YEARS_BETWEEN_PARENT_AND_CHILD)
        )
        use_counts &= ~(possible_child | (names_spouse & ~names_parent))
        candidate = names_spouse & names_parent & ~supported[member]
        available += candidate
        # Break ties by person id so that input order doesn't matter.
        younger += candidate & (
            (age[member] < age) | ((age[member] == age) & (ids[member] < ids))
        )
    shared = (
        use_counts & ~supported & (available >= own[spouse]) & (younger < own[spouse])
    )
    return matches & ~shared, shared


def entered_outside_household(person, period):
    """Who is entered as a caretaker outside the household."""
    if has_input_for_period(person.simulation, "nd_tanf_is_outside_household", period):
        return person("nd_tanf_is_outside_household", period)
    return person.filled_array(False)


def is_grandchild_by_entry(person, period):
    """Children whose entries show that neither caretaker is a parent."""
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    raises = is_caretaker & person("is_grandparent_raising_grandchild", year)
    first, second = co_resident_parent_indices(person, year)
    no_parent = qualifies & ~is_caretaker & (first < 0) & (second < 0)
    grandchild = (
        no_parent & (person.tax_unit.sum(no_parent) == 1) & person.tax_unit.any(raises)
    )
    # Both caretakers have accounted for every own child by id. A child
    # without ids can still have another parent in the home.
    own = person("own_children_in_household", year)
    if not np.any(no_parent) or not np.any(is_caretaker & (own > 0)):
        return grandchild
    linked = linked_child_count(person, year)
    accounted = (own > 0) & (own == linked)
    # Somebody else at home who reports a child whom no id names can be the parent.
    possible_parent = any_(person, year, ["is_parent", "is_mother", "is_father"])
    open_count = ~is_caretaker & ((own > linked) | possible_parent)
    # Support may be arrears if the same linked child is explicitly
    # identified as living with both able parents throughout the year.
    names_both = (
        qualifies
        & ~is_caretaker
        & (first >= 0)
        & (second >= 0)
        & is_caretaker[first]
        & is_caretaker[second]
    )
    confirmed = names_both.copy()
    for month in year.get_subperiods(MONTH):
        confirmed &= entered_left_out_child(person, month)
    relative = (
        no_parent
        & ~has_parent_ids(person, year)
        & (person.tax_unit.sum(is_caretaker) == 2)
        & (person.tax_unit.sum(is_caretaker & accounted) == 2)
        & ~person.household.any(
            entered_stepparent(person, period)
            | (entered_left_out_child(person, period) & ~confirmed)
            | open_count
        )
        & ~person.tax_unit.any(
            names_both & ~confirmed & gets_support_in_year(person, year)
        )
    )
    if np.any(relative):
        age = person("age", year)
        unit = person.tax_unit.reference_entity.members_entity_id
        for member in household_member_indices(person):
            caretaker = is_caretaker[member] & (unit[member] == unit)
            relative &= ~(
                (member >= 0)
                & ~caretaker
                & (age[member] - age >= MIN_YEARS_BETWEEN_PARENT_AND_CHILD)
            )
    return grandchild | relative


def _is_able(person, period, parameters):
    # Incapacity needs a condition that cuts work or child care for 30 days or
    # more. A disability finding by the Social Security Administration or age 65
    # shows it (N.D.A.C. 75-02-01.2-18). Otherwise the state's review team decides
    # on medical reports, and the four entries stand for its decision.
    p = parameters(period).gov.states.nd.dhs.tanf.deprivation
    entered = any_(
        person,
        period.this_year,
        [
            "is_disabled",
            "is_blind",
            "is_incapable_of_self_care",
            "is_permanently_and_totally_disabled",
        ],
    )
    receives_ssdi = person("social_security_disability", period) > 0
    aged = person("age_in_month", period) >= p.aged_parent_age
    ssi = person("nd_tanf_receives_ssi", period)
    return ~(entered | receives_ssdi | aged | ssi)


class nd_tanf_meets_deprivation_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the deprivation requirement for North Dakota TANF"
    documentation = (
        "Enter both parent IDs for two parents at home, including after a "
        "property sale. If every minor names just one spouse, matching full "
        "counts from both can also establish parentage on a sole return. "
        "A child meets the requirement if a parent has died, lives elsewhere, or is "
        "incapacitated, disabled or aged 65 or older. Parent ids name the parents. "
        "Without ids, the two caretakers on the child's tax return count as the "
        "parents, unless a dependent on that return is entered as a parent. So "
        "enter parent ids for a child who lives with a stepparent or with a couple "
        "of relatives. If somebody on that return gets or pays child or spousal "
        "support in any month of the year, one of the two may have the child with "
        "somebody else, in every month of that year. The same "
        "holds if one of them is fewer than 15 years older than the child, or if a "
        "dependent of 18 or older on that return is at least 15 years older. It "
        "holds too if the family already gets TANF (is_tanf_enrolled), if one of the "
        "two is entered as a grandparent who raises a grandchild "
        "(is_grandparent_raising_grandchild), or if somebody on that return is "
        "entered as a stepparent, a left-out child or outside the household. The "
        "child then meets it unless ids name two able parents. A child who is entered "
        "as left out (nd_tanf_is_left_out_child) doesn't meet it. "
        "Without ids, count each caretaker's own children without stepchildren "
        "(own_children_in_household). If both counts are positive and add up to "
        "the children without ids on the return, those children meet the requirement. "
        "An id naming a stepparent counts them as a parent unless entered as "
        "nd_tanf_is_stepparent that month, subject to the exceptions there, "
        "including the counts that identify children of both spouses. "
        "Enter is_disabled for an incapacitated parent without SSI or Social "
        "Security disability benefits. A pregnant woman without a child at home "
        "meets it unless she lives with her husband and both are able. An entry "
        "for one person sets everybody without an entry to false, so enter it for "
        "each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-14, -15 and -18, PDF pages 15-17
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=15",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_70_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_70_10.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_30.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_25_05.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        is_caretaker = person("nd_tanf_is_caretaker", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        is_child = qualifies & ~is_caretaker
        able = _is_able(person, period, parameters)

        # An id that names nobody at home names a parent who lives elsewhere.
        first, second = co_resident_parent_indices(person, year)
        linked_able_parents = (first >= 0) & (second >= 0) & able[first] & able[second]
        stepchild, _ = names_entered_stepparent(person, period, first, second, able)
        linked_able_parents &= ~stepchild

        # Without ids, two caretakers in this unit who share the child's return.
        unit = person.spm_unit.reference_entity.members_entity_id
        same_unit = (person.tax_unit.min(where(is_caretaker, unit, np.inf)) == unit) & (
            person.tax_unit.max(where(is_caretaker, unit, -1)) == unit
        )
        able_couple = same_unit & (person.tax_unit.sum(is_caretaker & able) == 2)
        # Support in or out shows a child with somebody else, and two minors with
        # several children can be a parent each. An adult can be too young to be the
        # parent, and a grown dependent can be the parent instead. In these cases only
        # ids name the parents.
        without_ids = is_child & ~has_parent_ids(person, year)
        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        support = (
            (person("child_support_received", year) > 0)
            | (person("alimony_income", year) > 0)
            | (paid > 0)
        )
        # An entry can show it too: somebody's place in the household, a grandparent
        # who raises a grandchild, or TANF that the state already pays.
        shown = support | (
            is_caretaker & person("is_grandparent_raising_grandchild", year)
        )
        # A stepparent entry overrides a link only in its own month.
        contrary = (
            shown
            | entered_stepparent(person, period)
            | entered_outside_household(person, period)
        )
        # For children without IDs, retain the full-year inference.
        for month in year.get_subperiods(MONTH):
            received = person("nd_tanf_child_support_received", month)
            contrary = contrary | (received > 0)
            enrolled = person.spm_unit("is_tanf_enrolled", month)
            shown = (
                shown
                | (received > 0)
                | enrolled
                | entered_stepparent(person, month)
                | entered_left_out_child(person, month)
                | entered_outside_household(person, month)
            )
        adults = person.tax_unit.any(person("is_tax_unit_head_or_spouse", year))
        several = person.tax_unit.sum(without_ids) > 1
        age = person("age", year)
        over_oldest = age - person.tax_unit.max(where(without_ids, age, -np.inf))
        over_youngest = age - person.tax_unit.min(where(without_ids, age, np.inf))
        other_parent = where(
            is_caretaker,
            over_oldest < MIN_YEARS_BETWEEN_PARENT_AND_CHILD,
            person("is_adult", year)
            & (over_youngest >= MIN_YEARS_BETWEEN_PARENT_AND_CHILD),
        )
        # Each spouse can have a deprived child from before (400-19-45-05).
        own = where(is_caretaker, person("own_children_in_household", year), 0)
        separate_children = (person.tax_unit.sum(own > 0) == 2) & (
            person.tax_unit.sum(own) == person.tax_unit.sum(without_ids)
        )
        unclear = (
            person.tax_unit.any(shown | other_parent)
            | (~adults & several)
            | separate_children
        )
        able_couple = able_couple & ~(person.tax_unit.any(without_ids) & unclear)
        entered_as_parent = any_(person, year, ["is_parent", "is_mother", "is_father"])
        young_parent = person.tax_unit.any(~is_caretaker & entered_as_parent)

        # Every child must name exactly one of the two filers. A grown
        # dependent could exhaust a count, and an absent ID is evidence
        # against filling in the other spouse.
        if np.any(is_caretaker & (own > 0)):
            home = person.household
            tax_id = person.tax_unit.reference_entity.members_entity_id
            one_id = (person("parent_1_id", year) != 0) ^ (
                person("parent_2_id", year) != 0
            )
            named = np.maximum(first, second)
            minor = is_child & person("is_child", year)
            children = home.sum(minor)
            spouse = is_caretaker & person("is_tax_unit_head_or_spouse", year)
            full = spouse & able & same_unit & (own == children) & (own > 0)
            consistent = (
                (home.min(tax_id) == home.max(tax_id))
                & (home.sum(full) == 2)
                & ~home.any(
                    ~(full | (minor & one_id & (named >= 0) & spouse[named]))
                    | (spouse & has_parent_ids(person, year))
                    | (~spouse & entered_as_parent)
                    | contrary
                )
            )
            linked_able_parents = linked_able_parents | (minor & consistent)

        able_parents = where(
            has_parent_ids(person, year),
            linked_able_parents,
            able_couple & ~young_parent,
        )
        # A child who is entered as left out has two able parents at home.
        able_parents = able_parents | entered_left_out_child(person, period)
        deprived = is_child & ~able_parents
        # A child who is pregnant, or whose own child is deprived, can have a case
        # of her own in her parents' home (400-19-45-25-05, note 1, and -25-20).
        own_case = person("is_pregnant", period) | (
            linked_child_count(person, year, deprived) > 0
        )
        # A pregnant caretaker who lives with her husband needs his incapacity or
        # her own (400-19-45-30). With a child at home, the child has to meet it.
        has_child_with_able_parents = (
            linked_child_count(person, year, is_child & able_parents) > 0
        )
        return where(
            is_caretaker,
            ~able_couple & ~has_child_with_able_parents,
            deprived | (is_child & own_case),
        )
