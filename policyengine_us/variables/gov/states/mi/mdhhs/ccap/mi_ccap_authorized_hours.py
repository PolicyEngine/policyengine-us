from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def _filers_without_ties(person, period, in_care, head_or_spouse):
    """Filers who are neither a child's parent nor a parent's spouse or relative."""
    year = period.this_year
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    adult = each_age_in_month(person, period) >= 18
    first, second = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    at_home = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        valid = in_care & (index >= 0) & (units[index] == units)
        named[index[valid]] = True
        at_home |= valid

    # A missing parent ID can stand for another adult in the home.
    id_1 = person("parent_1_id", year)
    id_2 = person("parent_2_id", year)
    complete = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2) & at_home
    unsettled = in_care & ~complete
    # Spouses on two returns can share a marital unit, be the household's one
    # head and one spouse, or be the two adults of a married family.
    family = person.family
    married = family("is_married", year) & (family.sum(adult) == 2)
    head = person("is_household_head", year)
    partner = person("is_household_spouse", year)
    pair = (head | partner) & (unit.sum(head) == 1) & (unit.sum(partner) == 1)
    with_parent = (
        person.marital_unit.any(named)
        | person.tax_unit.any(named)
        | person.tax_unit("cohabitating_spouses", year)
        | (married & family.any(named))
        | (pair & unit.any(pair & named))
    )
    return (
        head_or_spouse
        & unit.any(in_care)
        & ~unit.any(unsettled)
        & (first < 0)
        & (second < 0)
        & (linked_child_count(person, year) == 0)
        & (person("own_children_in_household", year) == 0)
        & ~with_parent
        # Entering false keeps a legal guardian or foster parent in the group.
        & ~reported(person, "mi_ccap_is_outside_program_group", period)
    )


def _need_per_parent(person, period, p, weekly_hours):
    # BEM 710 p.1: biweekly need hours = activity hours over the two-week
    # pay period, plus 10 hours of travel time per pay period for each
    # need reason, rounded up to the next whole hour. We read work hours
    # before labor supply responses to avoid a circular dependency with
    # the labor supply model. We don't track meal periods.
    biweekly_hours = weekly_hours * 2
    travel = where(
        biweekly_hours > 0, p.authorized_hours.travel_hours_per_pay_period, 0
    )
    # BEM 703 p.9-12 and 710 p.1: class, lab and study hours count too, and each
    # need reason adds its own travel time.
    if p.authorized_hours.school_hours_count:
        school_hours = 2 * max_(
            person("mi_ccap_weekly_school_hours", period.this_year), 0
        )
        travel = travel + where(
            school_hours > 0, p.authorized_hours.travel_hours_per_pay_period, 0
        )
        biweekly_hours = biweekly_hours + school_hours
    return np.ceil(biweekly_hours + travel)


def _parent_hours(spm_unit, period, p):
    person = spm_unit.members
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
    need_per_parent = _need_per_parent(person, period, p, weekly_hours)
    # BEM 703 p. 4 identifies parents separately for each child.
    # The unit maximum includes adult tax dependents. A child's
    # own authorization can be lower than this maximum.
    year = period.this_year
    in_care = person("mi_ccap_child_in_care", period)
    outside = person("mi_ccap_is_outside_program_group", period) | _filers_without_ties(
        person, period, in_care, is_head_or_spouse
    )
    adult = ~outside & (each_age_in_month(person, period) >= 18)
    # A parent ID establishes the relationship even before 18.
    # Keep the adult test for parents inferred without IDs.
    named_count = linked_child_count(person, year, in_care)
    linked_parent = (
        ~outside
        & (adult | (named_count > 0))
        & is_parent_of_child_in_spm_unit(person, year, in_care)
    )
    # A stepparent counts too, but not a couple paired by age alone.
    couple = person.marital_unit
    stepparent = adult & couple.any(linked_parent)
    stepparent &= ~couple("is_couple_inferred_from_ages", year)
    filer = ~outside & is_head_or_spouse
    parent = filer | linked_parent | stepparent
    # Work hours cannot measure school or protective services.
    # Keep the unit maximum if any parent's hours are incomplete.
    # An entry of is_full_time_student for one person hides the
    # school of everybody without one, so read its inputs too.
    school = [
        "is_full_time_student",
        "is_full_time_college_student",
        "is_in_secondary_school",
    ]
    measured = (
        (weekly_hours > 0)
        & (add(person, year, school) == 0)
        & ~person("receives_or_needs_protective_services", year)
    )
    # A parent may be a dependent on the return of a relative
    # who left the program group. The shared maximum fits such a
    # parent only if every child in care has the same parents.
    every_child = named_count == person.spm_unit.sum(in_care)
    same_parents = spm_unit.any(linked_parent) & ~spm_unit.any(
        linked_parent & ~every_child
    )
    use_parent_hours = (
        (spm_unit.any(outside) | spm_unit.any(linked_parent & ~adult))
        & (spm_unit.any(filer) | same_parents)
        & ~spm_unit.any(parent & ~measured)
    )
    return (
        need_per_parent,
        measured,
        linked_parent,
        adult,
        outside,
        use_parent_hours,
        parent,
    )


class mi_ccap_authorized_hours(Variable):
    value_type = float
    entity = SPMUnit
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.MI
    label = "Michigan CDC authorized hours per two-week pay period"
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4",
        # PDF pages 1-2
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/710.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap
        is_head_or_spouse = spm_unit.members(
            "is_tax_unit_head_or_spouse", period.this_year
        )
        if p.two_parent_uses_highest_hours and p.eligibility.child_specific_payments:
            need_per_parent, _, _, _, _, use_parent_hours, parent = _parent_hours(
                spm_unit, period, p
            )
            counted = where(
                spm_unit.project(use_parent_hours), parent, is_head_or_spouse
            )
        else:
            weekly_hours = spm_unit.members(
                "weekly_hours_worked_before_lsr", period.this_year
            )
            need_per_parent = _need_per_parent(
                spm_unit.members, period, p, weekly_hours
            )
            counted = is_head_or_spouse
        # BEM 710 p.2: for two-parent households, authorize on the parent with
        # the highest need hours (effective 2024-11-03). Heads and spouses
        # stand in for parents when relationships are unresolved.
        if p.two_parent_uses_highest_hours:
            need_hours = spm_unit.max(where(counted, need_per_parent, 0))
        else:  # noqa
            # Prior rule (before 2024-11-03): authorize on the fewest hours.
            need_hours = spm_unit.min(where(is_head_or_spouse, need_per_parent, np.inf))
        return p.authorized_hours.tiers.calc(need_hours)
