from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.is_aca_family_tier_dependent_child import (
    family_tier_child_condition_for_policy,
)


class FamilyTierCategory(Enum):
    INDIVIDUAL_AGE_RATED = "Individual age rated"
    ONE_ADULT = "One_adult"
    TWO_ADULTS = "Two_adults"
    ONE_ADULT_AND_ONE_OR_MORE_CHILDREN = "One_adult_and_one_or_more_children"
    TWO_ADULTS_AND_ONE_OR_MORE_CHILDREN = "Two_adults_and_one_or_more_children"
    CHILD_ONLY = "Child_only"


def marketplace_family_tier_enrollees(person, period):
    pays_premium = person("pays_aca_premium", period)
    if has_input_for_period(person.simulation, "pays_aca_premium", period.this_year):
        return pays_premium

    state_code = person.household("state_code", period)
    # Vermont's family tiers use enrollment before the age-rated child cap.
    return where(
        state_code == state_code.possible_values.VT,
        person("is_aca_marketplace_enrollee", period.this_year),
        pays_premium,
    )


def coverage_family_tier_enrollees(person, period):
    """Enrollees the premium tax credit benchmark counts.

    Every Marketplace enrollee counts, so a child who adds no age-rated
    premium to the whole policy can add one to a smaller coverage family. In
    Vermont the whole policy's family-tier enrollees count instead, so a
    supplied pays_aca_premium takes precedence there, as it does for slcsp.
    aca_ptc_slcsp prices the coverage family over these, and reuses slcsp
    only when neither these nor the Marketplace enrollees include anyone
    outside the tax family. aca_ptc_coverage_family_premium splits a shared
    premium over Marketplace enrollment instead, unless aca_ptc_slcsp is
    supplied.
    """
    state_code = person.household("state_code", period)
    return where(
        state_code == state_code.possible_values.VT,
        marketplace_family_tier_enrollees(person, period),
        person("is_aca_marketplace_enrollee", period.this_year),
    )


def marketplace_family_tier_members(person, period, parameters):
    """Enrollees and child classification for the whole Marketplace policy.

    The silver and bronze tier categories and multipliers all use these, so
    both tiers classify and count the same enrollees.
    """
    enrolled = marketplace_family_tier_enrollees(person, period)
    child = family_tier_child_condition_for_policy(person, period, parameters)
    return enrolled, child


def family_tier_category(tax_unit, period, parameters, enrolled, child):
    """
    Determine the family tier category for premium calculation in states
    that use family tiers instead of individual age rating, counting only
    the members flagged in `enrolled` (a person-level boolean array). `child`
    flags the members who meet the family-tier child test.

    Categories for both NY and VT:
    - One_adult
    - Two_adults
    - One_adult_and_one_or_more_children
    - Two_adults_and_one_or_more_children
    - Child_only
    """
    # Get inputs
    state_code = tax_unit.household("state_code_str", period)

    person = tax_unit.members
    dependent_child = enrolled & child
    non_dependent_adult_count = tax_unit.sum(enrolled & ~dependent_child)
    anchored_child_count = tax_unit.sum(dependent_child)

    under_child_only_age = (
        person("age_in_month", period) <= parameters(period).gov.aca.slcsp.max_child_age
    )
    child_only_child = enrolled & under_child_only_age
    unanchored_adult_count = tax_unit.sum(enrolled & ~child_only_child)
    unanchored_child_count = tax_unit.sum(child_only_child)
    has_adult_anchor = non_dependent_adult_count > 0
    eligible_adult_count = where(
        has_adult_anchor,
        non_dependent_adult_count,
        unanchored_adult_count,
    )
    eligible_child_count = where(
        has_adult_anchor,
        anchored_child_count,
        unanchored_child_count,
    )

    # Common conditions for both states
    one_adult_no_children = (eligible_adult_count == 1) & (eligible_child_count == 0)
    two_plus_adults_no_children = (eligible_adult_count >= 2) & (
        eligible_child_count == 0
    )
    one_adult_with_children = (eligible_adult_count == 1) & (eligible_child_count > 0)
    two_plus_adults_with_children = (eligible_adult_count >= 2) & (
        eligible_child_count > 0
    )

    child_only = (
        ((state_code == "NY") | (state_code == "VT"))
        & (eligible_adult_count == 0)
        & (eligible_child_count > 0)
    )

    return select(
        [
            # Apply conditions only to family tier states
            child_only,
            one_adult_no_children,
            two_plus_adults_no_children,
            one_adult_with_children,
            two_plus_adults_with_children,
        ],
        [
            FamilyTierCategory.CHILD_ONLY,
            FamilyTierCategory.ONE_ADULT,
            FamilyTierCategory.TWO_ADULTS,
            FamilyTierCategory.ONE_ADULT_AND_ONE_OR_MORE_CHILDREN,
            FamilyTierCategory.TWO_ADULTS_AND_ONE_OR_MORE_CHILDREN,
        ],
        default=FamilyTierCategory.INDIVIDUAL_AGE_RATED,
    )


class slcsp_family_tier_category(Variable):
    value_type = Enum
    entity = TaxUnit
    possible_values = FamilyTierCategory
    default_value = FamilyTierCategory.INDIVIDUAL_AGE_RATED
    definition_period = MONTH
    label = "ACA family tier category for premium calculation"
    defined_for = "slcsp_family_tier_applies"

    def formula(tax_unit, period, parameters):
        enrolled, child = marketplace_family_tier_members(
            tax_unit.members, period, parameters
        )
        return family_tier_category(tax_unit, period, parameters, enrolled, child)
