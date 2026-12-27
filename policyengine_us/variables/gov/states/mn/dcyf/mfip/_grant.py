from policyengine_us.model_api import (
    add,
    any_month,
    has_input_for_period,
    max_,
    min_,
    where,
)
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._child_support_paid import (
    deduct_child_support_paid,
)
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._yearly_countable_income import (
    yearly_grant_is_at_least,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def mfip_grant(spm_unit, period, parameters):
    """The monthly MFIP grant, cash and food together.

    Minn. Stat. 142G.16, subd. 2, takes countable income off the family wage level
    and the full transitional standard, which holds both portions.
    """
    full_ts = spm_unit("mn_mfip_full_transitional_standard", period)
    family_wage_level = spm_unit("mn_mfip_family_wage_level", period)
    countable_earned = spm_unit("mn_mfip_countable_earned_income", period)
    countable_unearned = spm_unit("mn_mfip_countable_unearned_income", period)
    countable_earned, countable_unearned = deduct_child_support_paid(
        spm_unit, period, parameters, countable_earned, countable_unearned
    )
    # Step 1: Subtract countable earned from FWL, floor at 0
    fwl_minus_earned = max_(family_wage_level - countable_earned, 0)
    # Step 2: Cap at full transitional standard
    earned_based_benefit = min_(fwl_minus_earned, full_ts)
    # Step 3: Subtract countable unearned income, floor at 0
    after_unearned = max_(earned_based_benefit - countable_unearned, 0)
    # Cap at full TS (guards against negative unearned inflating benefit)
    return min_(after_unearned, full_ts)


def payable_grant(spm_unit, period, parameters):
    """The monthly MFIP grant, or 0 if it is less than the smallest one.

    "To be eligible for MFIP, the result ... must be at least $1" (142G.16, subd.
    2). The year's cents decide, because the stored monthly amount can be a little
    off. For the same reason a grant of exactly $1 could be stored as less.
    """
    grant = mfip_grant(spm_unit, period, parameters)
    minimum = parameters(period).gov.states.mn.dcyf.mfip.minimum_grant
    enough = yearly_grant_is_at_least(minimum, spm_unit, period, parameters)
    return where(enough, max_(grant, minimum), 0)


def in_assistance_unit(spm_unit, period):
    """Whether each member can be in the MFIP unit.

    MFIP leaves out SSI and Minnesota Supplemental Aid recipients and foster
    children (142G.17, subd. 3), and undocumented members (142G.11, subd. 1). A
    child in foster care in any month is left out for the whole year here: SNAP
    counts a twelfth of the year's tanf, so the housing assistance grant of the
    other months would lower the SNAP of the months in foster care.
    """
    person = spm_unit.members
    status = person("immigration_status", period.this_year)
    return ~(
        (person("ssi", period) > 0)
        | person("receives_ssi", period)
        | (person("mn_msa_person", period) > 0)
        | any_month(person, period.this_year, ["is_in_foster_care"])
        | (status == status.possible_values.UNDOCUMENTED)
    )


def is_adult(spm_unit, period, parameters):
    """Whether each member is too old to be a minor child."""
    person = spm_unit.members
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    is_student = person("is_in_secondary_school", period.this_year)
    age_limit = where(is_student, p.student, p.non_student)
    return person("age", period.this_year) >= age_limit


def is_caregiver(spm_unit, period, parameters):
    """Whether each member is an adult, a parent or pregnant."""
    person = spm_unit.members
    return (
        is_adult(spm_unit, period, parameters)
        | person("is_parent", period.this_year)
        | person("is_pregnant", period)
    )


def is_raised_by_relatives(spm_unit, period, parameters):
    """Whether entries show that the adults raise somebody else's children.

    Such a caregiver can choose to stay out of the unit (142G.17, subd. 4), and
    nothing says what they chose. The entries show it if every minor child has a
    parent id and none names an adult in the family, or if a member is a
    grandparent raising a grandchild.
    """
    person = spm_unit.members
    year = period.this_year
    adult = is_adult(spm_unit, period, parameters)
    ids_for_all = spm_unit.any(~adult) & spm_unit.all(
        adult | has_parent_ids(person, year)
    )
    named_adult = adult & (linked_child_count(person, year, ~adult) > 0)
    only_other_adults = spm_unit.any(adult) & ~spm_unit.any(named_adult)
    return (ids_for_all & only_other_adults) | spm_unit.any(
        person("is_grandparent_raising_grandchild", year)
    )


def unit_is_everybody(spm_unit, period, parameters):
    """Whether everybody in the family is in its MFIP unit.

    The unit holds the minor children, their parents and the parents' spouses
    (142G.17, subd. 2). One adult or one married couple counts as the parents,
    unless entries show that they are relatives. Two other adults do only if the
    parent ids of a minor child name both. Another adult isn't in the unit, and a
    minor parent is in a unit of their own.
    """
    person = spm_unit.members
    year = period.this_year
    adult = is_adult(spm_unit, period, parameters)
    adults = person.spm_unit.sum(adult)
    one_couple = spm_unit.all(~adult | (person.marital_unit.sum(adult) == adults))
    parent_1, parent_2 = co_resident_parent_indices(person, year)
    child_of_both = ~adult & (parent_1 >= 0) & (parent_2 >= 0)
    both_parents = spm_unit.any(child_of_both & (adults == 2))
    minor_parent = ~adult & person("is_parent", year) & (adults > 0)
    return (
        spm_unit.all(in_assistance_unit(spm_unit, period))
        & (one_couple | both_parents)
        & ~spm_unit.any(minor_parent)
        & ~is_raised_by_relatives(spm_unit, period, parameters)
    )


def housing_grant_only_in_other_months(spm_unit, period, parameters):
    """Whether a family without MFIP food or a housing assistance grant this month
    gets the grant in another month of the year.

    The year's tanf amount holds that grant. SNAP counts a twelfth of tanf in every
    month, and a family with tanf is categorically eligible for SNAP.
    """
    year = period.this_year
    if parameters(year).gov.hhs.tanf.abolish_tanf or has_input_for_period(
        spm_unit.simulation, "tanf", year
    ):
        return False
    grant = "mn_mfip_housing_assistance_grant"
    return (
        (add(spm_unit, year, [grant]) > 0)
        & (spm_unit(grant, period) == 0)
        & (spm_unit("mn_mfip_food_assistance", period) == 0)
        & spm_unit("takes_up_tanf_if_eligible", year)
        & spm_unit("takes_up_snap_if_eligible", year)
    )


def has_member_outside_grant(spm_unit, period, parameters):
    """Whether somebody isn't in the unit, or is no citizen or qualified noncitizen.

    The model sizes the grant by everybody. So such a family keeps the regular
    SNAP calculation, and no rent subsidy counts against its MFIP cash.
    """
    person = spm_unit.members
    return ~unit_is_everybody(spm_unit, period, parameters) | spm_unit.any(
        ~person("is_citizen_or_legal_immigrant", period.this_year)
    )
