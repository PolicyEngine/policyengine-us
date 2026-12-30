from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)

# Someone at least this many years younger may be a person's child. Not
# parameterized because this is an imputation rather than a policy rule.
PARENT_AGE_GAP = 15


def nd_parent_deprivation(person, period, state, deprivation):
    """Grounds for North Dakota’s annual parent test."""
    # The annual group can be reached in any month. Incapacity is
    # approximated by disability or blindness, including SSI disability.
    usual = person("weekly_hours_worked", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    under_hours = np.zeros(person.count, dtype=bool)
    for month in period.get_subperiods(MONTH):
        reported = person("medicaid_parent_work_hours", month)
        # An entry for one parent leaves an unreported spouse on their
        # own usual hours. Explicit zero hours count as unemployment.
        hours = where(reported >= 0, reported, usual)
        under_hours |= hours < deprivation.unemployed_parent_hours
    incapacitated = any_(person, period, ["is_disabled", "is_blind", "is_ssi_disabled"])
    aged = (state == "ND") & (person("age", period) >= deprivation.nd_aged_parent_age)
    return under_hours | incapacitated | aged


def cares_for_deprived_child(person, period, ground):
    """Match the deprived child to the caretaker in Utah and North Dakota."""

    # A reported parent outside the home stands for continued absence
    # or death. An unknown or repeated id does not establish absence.
    first, second = co_resident_parent_indices(person, period)
    id1 = person("parent_1_id", period)
    id2 = person("parent_2_id", period)
    absent = ((id1 != 0) & (first < 0)) | ((id2 != 0) & (id2 != id1) & (second < 0))
    linked = ((first >= 0) & ground[first]) | ((second >= 0) & ground[second])
    # A joint return supplies a proxy for missing parental links. Two
    # co-resident parents take precedence over the child's filing unit,
    # including where only one parent claims the child.
    filer = person("is_tax_unit_head_or_spouse", period) & ~person(
        "is_tax_unit_dependent", period
    )
    proxy = person.tax_unit.any(
        person("is_single_parent_household", period) | (filer & ground)
    )
    incomplete = (first < 0) | (second < 0)
    deprived = person("is_medicaid_dependent_child", period) & (
        absent | linked | (incomplete & proxy)
    )
    # A dependent caretaker must care for the child who meets the test.
    return (filer & person.tax_unit.any(deprived)) | (
        linked_child_count(person, period, deprived) > 0
    )


def counts_partly_named_child(person, period, covered):
    """Whether a filer's own child count reaches a covered child elsewhere at home.

    A child's ids can name one parent and leave the other out. The filer may be
    the other parent of such a child on another return if they entered more
    own_children_in_household than these explain: the people at home whose ids
    name them, the younger dependents on their return who don't name them and
    have room for another parent, and everyone without ids on another return
    who is young enough to be their child, such as a grown child.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    # A second id that repeats the first names no second parent.
    named_parents = (parent_1 != 0).astype(int) + (
        (parent_2 != 0) & (parent_2 != parent_1)
    )
    partly_named = covered & (named_parents == 1)
    elsewhere = person.household.sum(partly_named) > person.tax_unit.sum(partly_named)
    if not np.any(elsewhere):
        return elsewhere
    first, second = co_resident_parent_indices(person, period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", period)
    filer = person("is_tax_unit_head_or_spouse", period)
    has_room = (
        person("is_tax_unit_dependent", period)
        & (named_parents < 2)
        & (age < person.tax_unit.max(where(filer, age, 0)))
    )
    names_own_filer = ((first >= 0) & (tax_unit[first] == tax_unit)) | (
        (second >= 0) & (tax_unit[second] == tax_unit)
    )
    # A count that also fits people without ids shows nothing about the child.
    couple = person.marital_unit.reference_entity.members_entity_id
    possible_children = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible_children += (
            (member >= 0)
            & (named_parents[member] == 0)
            & (tax_unit[member] != tax_unit)
            & (couple[member] != couple)
            & (age - age[member] >= PARENT_AGE_GAP)
        )
    explained = (
        possible_children
        + linked_child_count(person, period)
        + person.tax_unit.sum(has_room)
        - linked_child_count(person, period, has_room & names_own_filer)
    )
    return elsewhere & (person("own_children_in_household", period) > explained)


class is_parent_for_medicaid_nfc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent non-financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-R-37-82-701",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=25",
        "https://www.nd.gov/dhs/policymanuals/51003/Content/510-03-35-10.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345_Parents_and_Caretaker_Relatives_Category.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-2_Deprivation_of_Support.htm",
    )

    def formula(person, period, parameters):
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        p = categories.parent
        state = person.household("state_code_str", period)
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        requires_deprivation = p.requires_deprivation[state].astype(bool)
        is_single_parent = person("is_single_parent_household", period)
        qualifies = is_caretaker & (~requires_deprivation | is_single_parent)
        # Annual parameters use January 1, so Hawaii's November 10, 2016
        # amendment first affects the 2017 calculation.
        needs_enrollment = (state == "HI") & p.dependent_child.hi_requires_enrollment
        needs_eligibility = state == "MT"
        restricted = needs_enrollment | needs_eligibility
        # North Dakota and Utah use state support tests in place of
        # the single-parent proxy. A Utah first pregnancy may qualify
        # a parent before the household includes a dependent child.
        nd = (state == "ND") & requires_deprivation
        if (nd & is_caretaker).any():
            ground = nd_parent_deprivation(person, period, state, p.deprivation)
            deprived = cares_for_deprived_child(person, period, ground)
            qualifies = where(nd, is_caretaker & deprived, qualifies)
        ut = (state == "UT") & requires_deprivation
        if ut.any():
            # A yearly read of a monthly flag sees only December.
            eligible = any_month(person, period, ["ut_medicaid_deprived_child_parent"])
            qualifies = where(ut, eligible, qualifies)
        # A child's own coverage can't be worked out before the first year of the
        # list of covered categories, so the group then stays without this test.
        has_child_coverage = hasattr(categories, "covered")
        if not has_child_coverage or not (qualifies & restricted).any():
            return qualifies

        # Both coverage variables evaluate the parent group for everyone.
        # Hold this test fixed in a private branch. A child's own Medicaid
        # result is unchanged: a dependent cannot be the caretaker filer, and
        # a child who files qualifies as a child up to a higher income.
        simulation = person.simulation
        name = f"{simulation.branch_name}_medicaid_parent_child_{period}"
        with temporary_override_branch(
            simulation, name, period, {"is_parent_for_medicaid_nfc": qualifies}
        ) as branch:
            child_person = branch.populations["person"]
            eligible = child_person("is_medicaid_eligible", period)
            if needs_enrollment.any():
                enrolled = child_person("medicaid_enrolled", period)
                eligible = where(needs_enrollment, enrolled, eligible)

        # The same child must meet both the relationship and coverage tests.
        child = person("is_medicaid_dependent_child", period)
        claims_child = person.tax_unit.any(child & eligible)
        # The child can be on another return: 42 CFR 435.4 asks for a child
        # the caretaker lives with and doesn't require them to claim the
        # child. Parent ids name the child's parents, and a parent's spouse
        # at home is a caretaker too (paragraph (2) of the definition).
        age_limit = p.dependent_child.age_limit[state]
        covered = eligible & (person("age", period) < age_limit)
        is_parent = (linked_child_count(person, period, covered) > 0) | (
            counts_partly_named_child(person, period, covered)
        )
        home = person.household.reference_entity.members_entity_id
        couple = person.marital_unit
        couple_at_home = (couple.nb_persons() == 2) & (
            couple.min(home) == couple.max(home)
        )
        is_parents_spouse = couple_at_home & couple.any(is_parent)
        # Without ids, a child on another return in the home may be the
        # caretaker's or somebody else's, so the caretaker keeps the group.
        unnamed = covered & ~has_parent_ids(person, period)
        may_be_parent = person.household.sum(unnamed) > person.tax_unit.sum(unnamed)
        has_qualifying_child = (
            claims_child | is_parent | is_parents_spouse | may_be_parent
        )
        return qualifies & (~restricted | has_qualifying_child)
