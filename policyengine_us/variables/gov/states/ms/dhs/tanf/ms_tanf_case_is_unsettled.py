from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    is_under_age_limit,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._child_support import (
    is_paid_child_support,
    whom_child_support_can_be_for,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._storage_error import (
    is_at_most,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.eligibility.ms_tanf_is_deprived_of_parental_support import (
    can_work,
    earnings_before_losses,
    monthly_hours_worked,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_is_family_member import (
    MINIMUM_YEARS_OLDER_THAN_CHILD,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def child_support_is_open(person, period, parameters):
    """Child support that can be for somebody outside the case."""
    year = period.this_year
    limit = parameters(period).gov.states.ms.dhs.tanf.child_support_age_limit
    in_case = (
        person("ms_tanf_is_family_member", period)
        & person("is_citizen_or_legal_immigrant", year)
        & ~person("ms_tanf_receives_ssi", period)
    )
    is_entered_on_child, for_case, for_others = whom_child_support_can_be_for(
        person, period, in_case
    )
    # Support entered on a person under 21 can be the person's own. So can support
    # entered on somebody's child of 21 or older who isn't a parent.
    first, second = co_resident_parent_indices(person, year)
    can_be_own = is_under_age_limit(person, period, limit) | (
        ((first >= 0) | (second >= 0)) & ~person("is_parent", year)
    )
    return (
        is_paid_child_support(person, period)
        & ~is_entered_on_child
        & (for_others | (~in_case & (can_be_own | ~for_case)))
    )


def parents_are_open(person, period):
    """A child whose entries don't show which adults here are the parents."""
    year = period.this_year
    age = person("age", year)
    related = person("is_related_to_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    is_parent = person("is_parent", year)
    has_child_here = linked_child_count(person, year) > 0
    spouse = person("ssi_co_resident_spouse_index", year)
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    first, second = co_resident_parent_indices(person, year)
    has_first_id = person("parent_1_id", year) != 0
    has_second_id = person("parent_2_id", year) != 0

    def names(child, adult):
        return (adult >= 0) & ((first[child] == adult) | (second[child] == adult))

    child = np.flatnonzero(related & under_18)
    named = where(first[child] >= 0, first[child], second[child])
    can_be_second_parent = np.zeros(child.size, dtype=bool)
    candidates = np.zeros(child.size, dtype=int)
    one = two = np.full(child.size, -1)
    for member in group_member_indices(person.spm_unit):
        other = member[child]
        # A dependent less than 12 years older than the child isn't the parent.
        too_close = age[other] - age[child] < MINIMUM_YEARS_OLDER_THAN_CHILD
        possible = (other >= 0) & (other != child) & ~(dependent[other] & too_close)
        # With one parent named, another adult can be the second one. The ids can
        # show that the adult is a relative of the named parent, or the parent of
        # another child.
        can_be_second_parent |= (
            possible
            & (other != named)
            & ~under_18[other]
            & ~has_child_here[other]
            & ~names(named, other)
            & ~names(other, named)
            & ~names(named, first[other])
            & ~names(named, second[other])
        )
        # Without ids, count the people who can be a parent.
        is_candidate = possible & (~under_18[other] | is_parent[other])
        two = where(is_candidate & (candidates == 1), other, two)
        one = where(is_candidate & (candidates == 0), other, one)
        candidates += is_candidate
    # A couple, or two relatives less than 12 years apart, are the two parents.
    years_apart = np.abs(age[one] - age[two])
    are_two_parents = (candidates == 2) & (
        (spouse[one] == two)
        | (related[one] & related[two] & (years_apart < MINIMUM_YEARS_OLDER_THAN_CHILD))
    )
    is_open = np.zeros(person.count, dtype=bool)
    is_open[child] = where(
        has_first_id[child] | has_second_id[child],
        (named >= 0)
        & (has_first_id[child] != has_second_id[child])
        & can_be_second_parent,
        (candidates > 1) & ~are_two_parents,
    )
    return is_open


def work_is_open(person, period, parameters):
    """A child of two parents who can work and whose hours the model can't test.

    It doesn't test the hours of two parents who count without the ids. If the ids
    bring in one of them, the test needs the hours of the main earner. It also needs
    earnings: hours of 100 or more without any can come from an earlier job, or from
    a business at a loss.
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    able = can_work(person, period, parameters)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    has_work = sum(person(source, period) != 0 for source in sources) > 0
    earnings = earnings_before_losses(person, period, parameters)
    hours = monthly_hours_worked(person, period)
    limit = parameters(period).gov.states.ms.dhs.tanf.unemployed_parent_hours
    no_hours = related & has_work & (hours == 0)
    works_full_time = is_at_most(limit, hours)
    hours_are_open = (
        (no_hours[first] & (earnings[first] >= earnings[second]))
        | (no_hours[second] & (earnings[second] >= earnings[first]))
        | (
            (earnings[first] == 0)
            & (earnings[second] == 0)
            & (works_full_time[first] | works_full_time[second])
        )
    )
    return (
        related
        & person("ms_tanf_meets_child_age_limit", period)
        & (first >= 0)
        & (second >= 0)
        & able[first]
        & able[second]
        & ((related[first] & related[second]) | hours_are_open)
    )


def is_one_of_two_sets(person, period):
    """A child next to another one whose parents here are other people.

    The manual makes two cases, and the model makes one. A parent under 18 and the
    child share a case. The children of a couple aren't two sets here, although the
    manual makes two cases if the couple has no common child (PDF page 457).
    """
    year = period.this_year
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    spouse = person("ssi_co_resident_spouse_index", year)
    first, second = co_resident_parent_indices(person, year)
    has_grown_parent = (
        person("is_related_to_head_or_spouse", year)
        & under_18
        & ((first >= 0) | (second >= 0))
        & ~((first >= 0) & under_18[first])
        & ~((second >= 0) & under_18[second])
    )
    child = np.flatnonzero(has_grown_parent)
    parents = (first[child], second[child])
    spouses = [where(parent >= 0, spouse[parent], -1) for parent in parents]
    is_open = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        other = member[child]
        connected = np.zeros(child.size, dtype=bool)
        for adult in (*parents, *spouses):
            connected |= (adult >= 0) & (
                (first[other] == adult) | (second[other] == adult)
            )
        is_open[child] |= (other >= 0) & has_grown_parent[other] & ~connected
    return is_open


class ms_tanf_case_is_unsettled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF case that the entries leave open"
    documentation = (
        "True where families with the same entries have different grants by law. "
        "Every relative with an eligible status then counts, with all income, also "
        "on SSI, and a high school student of 18 counts as a child. There are four "
        "such cases. (1) Child support is entered on an adult, or on a parent under "
        "18, and somebody it can be for is outside the case. Enter the support on "
        "each child it is for. (2) A child's parent ids name one parent, and "
        "another adult here can be the second one; or a child has no ids, and the "
        "people who can be the parents aren't one person or a couple. Enter the "
        "ids. If the second parent lives elsewhere, enter an id that nobody here "
        "has. (3) The ids name two parents who can both work and who count without "
        "the ids, because the model doesn't test their hours of work. If one of them "
        "is marked as not related, the case is open only while the other one works, "
        "earns at least as much and has no weekly_hours_worked, or while neither has "
        "earnings and one has 100 hours a month or more. (4) Two sets of children "
        "have different parents here, because the model makes one case of them and "
        "the manual makes two."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=152",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=228",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=456",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        return spm_unit.any(
            child_support_is_open(person, period, parameters)
            | parents_are_open(person, period)
            | work_is_open(person, period, parameters)
            | is_one_of_two_sets(person, period)
        )
