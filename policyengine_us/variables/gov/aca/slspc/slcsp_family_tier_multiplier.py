from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    FamilyTierCategory,
    marketplace_family_tier_members,
)


def ny_age_29_tier_factor(tax_unit, period, parameters, age_29_child):
    """New York's Age 29 factor where the unit covers an Age 29 dependent child.

    The factor is first dated 2023, and the model backdates it only to its
    first modeled year, 2015, so no value exists for 2014. For 2014 the
    factor is 1 and the parameter is not read: New York extended dependents
    use the ordinary child tier, and no 2014 family-tier premium, New York's
    or Vermont's, fails on the missing value.
    """
    if period.start.year < FIRST_MODELED_YEAR:
        return 1
    return where(
        tax_unit.any(age_29_child),
        parameters(period).gov.aca.ny_age_29_dependent_child_tier_multiplier,
        1,
    )


def family_tier_multiplier(
    tax_unit, period, parameters, family_category, enrolled, child
):
    """
    Family tier premium multiplier for `family_category`, counting only the
    members flagged in `enrolled` (a person-level boolean array). `child`
    flags the members who meet the family-tier child test.
    """
    p = parameters(period).gov.aca.family_tier_ratings
    state_code = tax_unit.household("state_code", period)
    in_ny = state_code == state_code.possible_values.NY

    one_adult = where(in_ny, p.ny.ONE_ADULT, p.vt.ONE_ADULT)
    two_adults = where(in_ny, p.ny.TWO_ADULTS, p.vt.TWO_ADULTS)
    one_adult_with_children = where(
        in_ny,
        p.ny.ONE_ADULT_AND_ONE_OR_MORE_CHILDREN,
        p.vt.ONE_ADULT_AND_ONE_OR_MORE_CHILDREN,
    )
    two_adults_with_children = where(
        in_ny,
        p.ny.TWO_ADULTS_AND_ONE_OR_MORE_CHILDREN,
        p.vt.TWO_ADULTS_AND_ONE_OR_MORE_CHILDREN,
    )
    # A New York child-only policy costs the child rate for each child, up to
    # three; Vermont charges one single rate for each child.
    enrollees = tax_unit.sum(enrolled)
    max_children = parameters(period).gov.aca.max_child_count
    child_only = where(
        in_ny,
        p.ny.CHILD_ONLY * clip(enrollees, 1, max_children),
        p.vt.CHILD_ONLY * enrollees,
    )

    base_multiplier = select(
        [
            family_category == FamilyTierCategory.ONE_ADULT,
            family_category == FamilyTierCategory.TWO_ADULTS,
            family_category == FamilyTierCategory.ONE_ADULT_AND_ONE_OR_MORE_CHILDREN,
            family_category == FamilyTierCategory.TWO_ADULTS_AND_ONE_OR_MORE_CHILDREN,
            family_category == FamilyTierCategory.CHILD_ONLY,
        ],
        [
            one_adult,
            two_adults,
            one_adult_with_children,
            two_adults_with_children,
            child_only,
        ],
        default=0,
    )

    person = tax_unit.members
    dependent_child = enrolled & child
    adult_count = tax_unit.sum(enrolled & ~dependent_child)
    extra_adults = max_(adult_count - 2, 0)
    age_29_child = enrolled & person("is_aca_ny_age_29_dependent_child", period)
    age_29_multiplier = ny_age_29_tier_factor(
        tax_unit, period, parameters, age_29_child
    )
    return base_multiplier * age_29_multiplier + extra_adults * one_adult


class slcsp_family_tier_multiplier(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA family tier multiplier for premium calculation"
    unit = "/1"
    definition_period = MONTH
    defined_for = "slcsp_family_tier_applies"
    reference = (
        "https://myportal.dfs.ny.gov/documents/538523/10367891/Aetna%2BLife_IND_OFFX_AETN-130549431_Application.pdf/cb70f6f0-e73e-4d0a-a946-f5259ec21b55#page=10",
        "https://www.law.cornell.edu/cfr/text/45/147.102#c_1",
    )
    documentation = (
        "For 2014 benchmark estimates, New York extended dependents use the "
        "ordinary child tier without an additional premium factor. As a "
        "methodology choice, calculations for 2015 through 2022 apply the "
        "New York Age 29 factor first dated 2023, which the model backdates "
        "to 2015."
    )

    def formula_2014(tax_unit, period, parameters):
        family_category = tax_unit("slcsp_family_tier_category", period)
        enrolled, child = marketplace_family_tier_members(
            tax_unit.members, period, parameters
        )
        return family_tier_multiplier(
            tax_unit, period, parameters, family_category, enrolled, child
        )
