from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import from_income_year
from policyengine_us.variables.gov.ed.pell_grant.sai.eligibility_type._external_claim import (
    children_claimed_elsewhere,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    possible_parent,
)

# From this many years younger, a separate filer can be the student's grown child
# whatever they report. From PARENT_AGE_GAP on, only if they report a child who
# isn't on their own return.
GROWN_CHILD_AGE_GAP = 16


def lives_with_child_claimed_from_elsewhere(person, period, year, parameters):
    """Does a qualifying child claimed outside the home belong to this filer?"""
    children, candidates, alternatives = children_claimed_elsewhere(
        person, period, year, parameters
    )
    has_ids = has_parent_ids(person, period)
    without_ids = possible_parent(person, period) & person.household.any(
        children & ~has_ids
    )
    # A child naming only an absent parent must belong to the filer if no
    # other child could explain the count. Do not count a named child twice.
    linked = linked_child_count(person, period)
    # A parent without a count reports at least one child.
    count = max_(
        person("own_children_in_household", period), person("is_parent", period)
    )
    # A shared parent identifies siblings. Check each candidate against
    # each filer so a sibling cannot rule out a different child.
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    absent = where(first != 0, first, second)
    # A grown child filing separately can explain the count. Without links
    # the child claimed away may then be a grandchild.
    age = person("age", period)
    unit = person.tax_unit.reference_entity.members_entity_id
    dependent = person("is_tax_unit_dependent", period)
    unlinked_filer = ~dependent & ~has_ids
    claimed = person.tax_unit.sum(dependent)
    reports_other_child = count > max_(linked, claimed)
    # A separate filer's dependents can account for their whole reported
    # count. Keep them as alternatives if another filer besides the student
    # reports a child outside their own return.
    reported = person("own_children_in_household", period)
    excess = ~dependent & (reported > claimed)
    other_excess = person.household.sum(excess) > excess
    covered = ~dependent & (reported > 0) & (reported <= claimed)
    accounted = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        accounted |= (member >= 0) & (unit[member] == unit) & covered[member]
    other_children = np.zeros(person.count)
    row = np.arange(person.count)
    home_first, home_second = co_resident_parent_indices(person, period)
    minimum_gap = where(reports_other_child, PARENT_AGE_GAP, GROWN_CHILD_AGE_GAP)
    grown_children = np.zeros(person.count)
    one_absent_parent = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        named = (home_first[member] == row) | (home_second[member] == row)
        other_children += (
            (member >= 0)
            & alternatives[member]
            & ~named
            & ((unit[member] == unit) | ~accounted[member] | other_excess)
        )
        grown_children += (
            (member >= 0)
            & unlinked_filer[member]
            & (unit[member] != unit)
            & (age - age[member] >= minimum_gap[member])
        )
        parent = absent[member]
        one_absent_parent |= (
            (member >= 0)
            & candidates[member]
            & (parent != 0)
            & (parent != first)
            & (parent != second)
        )
    # A grown child can explain the count for any child claimed away. The other
    # dependents at home explain it only for a child who names an absent parent.
    unexplained = count > linked + grown_children
    return (
        (linked_child_count(person, period, children) > 0)
        | (without_ids & unexplained)
        | (one_absent_parent & (count > linked + grown_children + other_children))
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
                home_parent = person.tax_unit.any(
                    ~dependent
                    & lives_with_child_claimed_from_elsewhere(
                        person, period, year, parameters
                    )
                )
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
