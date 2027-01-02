from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def qualifying_child(person, period, parameters):
    """Whether each person lifts the limit for a parent they live with."""
    p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care
    return (
        (person("age", period) < p.home_equity.family_exception.child_age_threshold)
        | person("is_blind", period)
        | person("is_disabled", period)
        | person("is_permanently_and_totally_disabled", period)
        # 42 U.S.C. 1396p(f)(2)(A)(ii)(II) defines the child's disability
        # by cross-reference to section 1614 (the SSI definition).
        | person("is_ssi_disabled", period)
    )


def may_have_own_child(person, period, parameters):
    """Whether a child at home may be the person's own and no entry settles it.

    This is about people on somebody else's return. For the head and spouse the
    exception already takes every related person at home for their child.
    """
    # A count settles it only if the children whose IDs name the person fill it.
    count = person("own_children_in_household", period)
    filled = count <= linked_child_count(person, period)
    settled = (reported(person, "own_children_in_household", period) & filled) | (
        reported(person, "medicaid_home_equity_limit_family_exception", period)
    )
    # A single ID leaves the other parent unknown.
    open_id = (person("parent_1_id", period) == 0) | (
        person("parent_2_id", period) == 0
    )
    possible = qualifying_child(person, period, parameters) & open_id
    age = person("age", period)
    youngest = person.household.min(where(possible, age, np.inf))
    return (
        ~settled
        & ~person("is_tax_unit_head_or_spouse", period)
        & (age - youngest >= PARENT_AGE_GAP)
    )


def family_exception(person, period, parameters):
    """Whether a spouse or a qualifying child at home lifts the limit."""
    receives_long_term_care = person(
        "receives_medicaid_long_term_care_services", period
    )
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    has_resident_spouse = person.marital_unit.nb_persons() == 2
    qualifying = qualifying_child(person, period, parameters)
    # Treat related household members as the head's or spouse's children.
    # Parent ids show the owner's own child on any return.
    related = person("is_related_to_head_or_spouse", period) & qualifying
    has_related_child = person.household.sum(related) > related
    has_own_child = linked_child_count(person, period, qualifying) > 0
    # The remaining count must include a qualifying child if it exceeds
    # the number of possible unlinked children who do not qualify.
    unnamed = person("own_children_in_household", period) - linked_child_count(
        person, period
    )
    if np.any(unnamed > 0):
        own_index = np.arange(person.count)
        age = person("age", period)
        first, second = co_resident_parent_indices(person, period)
        open_id = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        has_qualifying = np.zeros(person.count, dtype=bool)
        nonqualifying = np.zeros(person.count, dtype=int)
        for member in household_member_indices(person):
            candidate = (
                (member >= 0)
                & (age - age[member] >= PARENT_AGE_GAP)
                & open_id[member]
                & (first[member] != own_index)
                & (second[member] != own_index)
            )
            has_qualifying |= candidate & qualifying[member]
            nonqualifying += candidate & ~qualifying[member]
        has_own_child |= has_qualifying & (unnamed > nonqualifying)
    return receives_long_term_care & (
        has_resident_spouse | (is_head_or_spouse & has_related_child) | has_own_child
    )


class medicaid_home_equity_limit_family_exception(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid home equity limit family exception"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396p/#f-2"

    def formula(person, period, parameters):
        return family_exception(person, period, parameters)


def resident_family_exception(person, period, parameters):
    """The exception, worked out for everybody who didn't enter it.

    Once one person enters it, Core stores false for everybody else.
    """
    name = "medicaid_home_equity_limit_family_exception"
    exception = person(name, period)
    entered = reported(person, name, period)
    if np.any(entered):
        calculated = family_exception(person, period, parameters)
        exception = where(entered, exception, calculated)
    return exception
