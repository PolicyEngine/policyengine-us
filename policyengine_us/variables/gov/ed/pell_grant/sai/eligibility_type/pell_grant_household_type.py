from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import from_income_year
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


def lives_with_child_claimed_from_elsewhere(person, period):
    """Whether each person's own qualifying child lives with them, and no filer
    of the return that claims the child lives in that household."""
    dependent = person("is_tax_unit_dependent", period)
    household = person.household.reference_entity.members_entity_id
    claimant_at_home = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        claimant_at_home |= (
            (member >= 0) & ~dependent[member] & (household[member] == household)
        )
    # IRC 152(c)(3): under 19, a student under 24, or disabled at any age.
    qualifying_age = person("is_qualifying_child_dependent", period) | person(
        "is_permanently_and_totally_disabled", period
    )
    children = dependent & qualifying_age & ~claimant_at_home
    # A child without parent IDs belongs to a parent who has recorded a child that
    # no ID names, as with own_children_in_household.
    children_without_ids = children & ~has_parent_ids(person, period)
    return (linked_child_count(person, period, children) > 0) | (
        possible_parent(person, period)
        & (person.household.sum(children_without_ids) > 0)
    )


class PellGrantHouseholdType(Enum):
    DEPENDENT_SINGLE = "Dependent single"
    DEPENDENT_NOT_SINGLE = "Dependent not single"
    INDEPENDENT_SINGLE = "Independent single"
    INDEPENDENT_NOT_SINGLE = "Independent not single"


class pell_grant_household_type(Variable):
    value_type = Enum
    possible_values = PellGrantHouseholdType
    default_value = PellGrantHouseholdType.INDEPENDENT_SINGLE
    entity = Person
    definition_period = YEAR
    label = "Pell Grant household type"
    documentation = """
    "Single" means that the filers meet the filing condition in the
    statute's definition of a single parent. Whether an independent student
    is a parent is a separate question, in pell_grant_student_is_parent.
    """
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t26/s2/#b-1-A-i",
        "https://uscode.house.gov/us/usc/t26/s7703/#b",
        "https://fsapartners.ed.gov/sites/default/files/2025-06/202627StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=44",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        joint = person.tax_unit("tax_unit_is_joint", period)
        home_parent = person.tax_unit.any(
            ~dependent & lives_with_child_claimed_from_elsewhere(person, period)
        )

        def meets_filing_condition(year):
            # A single parent was a head of household, a surviving spouse or
            # eligible for the earned income credit in the tax year that the
            # award uses. The federal guide's Table 8 takes the last of these as
            # an unmarried filer who received the credit.
            filing_status = person.tax_unit("filing_status", year)
            status = filing_status.possible_values
            receives_eitc = person.tax_unit("eitc", year) > 0
            # IRC 7703(b) treats a separated parent who files a separate return as
            # unmarried when their dependent child of any age lives with them. The
            # modeled filing status covers only children under the age limit.
            resident_child = person("is_child_dependent", year) & person(
                "eitc_child_lived_with_taxpayer_more_than_half_year", year
            )
            separated_parent = (
                (filing_status == status.SEPARATE)
                & person.tax_unit("eitc_spouses_lived_apart_last_six_months", year)
                & person.tax_unit.any(resident_child)
            )
            meets = (
                (filing_status == status.HEAD_OF_HOUSEHOLD)
                | (filing_status == status.SURVIVING_SPOUSE)
                | receives_eitc
                | separated_parent
            )
            # IRC 2(b)(1)(A)(i) makes an unmarried parent who keeps up the home of
            # their qualifying child a head of household, even if the other parent
            # claims the child under section 152(e). The modeled filing status reads
            # only the people on the return, so it leaves that parent as single. Who
            # keeps up the home isn't an input, so assume that the parent does when no
            # one who claims the child lives there. An entered status stays as entered.
            if not has_input_for_period(person.simulation, "filing_status", year):
                meets = meets | ((filing_status == status.SINGLE) & home_parent)
            return meets

        single = ~joint & from_income_year(person, period, meets_filing_condition)

        return select(
            [
                dependent & single,
                dependent & ~single,
                ~dependent & single,
                ~dependent & ~single,
            ],
            [
                PellGrantHouseholdType.DEPENDENT_SINGLE,
                PellGrantHouseholdType.DEPENDENT_NOT_SINGLE,
                PellGrantHouseholdType.INDEPENDENT_SINGLE,
                PellGrantHouseholdType.INDEPENDENT_NOT_SINGLE,
            ],
        )
