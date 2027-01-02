from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_benefit_group_member import (
    parents_in_unit,
)


def has_eligible_status(person, year, parameters):
    """A citizen or a qualified noncitizen, 8.102.410.10(A) NMAC."""
    name = "is_citizen_or_legal_immigrant"
    eligible = person(name, year)
    if not has_input_for_period(person.simulation, name, year):
        return eligible
    # Core stores false for a person without an entry. Their
    # immigration status decides instead.
    status = person("immigration_status", year)
    qualified = parameters(year).gov.dhs.immigration.qualified_noncitizen_status
    by_status = (status == status.possible_values.CITIZEN) | np.isin(
        status.decode_to_str(), qualified
    )
    return where(reported(person, name, year), eligible, by_status)


def parent_by_count(person, period):
    # One or two adults can each identify all the children by count.
    child = person("nm_works_dependent_child_eligible", period) | (
        person("age_in_month", period) < 18
    )
    children = person.spm_unit.sum(child)
    own = person("own_children_in_household", period.this_year)
    all_children = ~child & (own == children) & (children > 1)
    return ((children == 1) & (own > 0)) | (
        all_children & (person.spm_unit.sum(all_children) <= 2)
    )


def case_member(person, period):
    """The roster, also for a person without an entry beside one who has it."""
    name = "nm_works_benefit_group_member"
    member = person(name, period)
    if not has_input_for_period(person.simulation, name, period):
        return member
    # Core stores false for a person without an entry.
    entered = reported(person, name, period)
    unit = person.spm_unit
    child = person("nm_works_dependent_child_eligible", period)
    # In a home with an entry, 8.102.400.10 NMAC still requires a child and
    # the child's parents. 8.102.410.12(C)(1) leaves out a person on SSI.
    on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    if has_input_for_period(person.simulation, "ssi", period):
        # An entry elsewhere masks this person's calculated SSI. Disability
        # alone does not establish that a payment is due.
        hidden = ~reported(person, "ssi", period)
        on_ssi = on_ssi | (
            hidden
            & person("takes_up_ssi_if_eligible", period.this_year)
            & (person("ssi_if_takes_up", period) > 0)
        )
    year = period.this_year
    required = child | parents_in_unit(person, year, child)
    required |= unit.any(child) & parent_by_count(person, period)
    # State Plan 9.3 includes a parent's spouse. Age alone can pair a
    # parent with another relative on the same return.
    couple = person.marital_unit
    married = (couple.nb_persons() == 2) & ~couple("is_couple_inferred_from_ages", year)
    spouse = person("is_tax_unit_spouse", year) & (
        married | reported(person, "is_tax_unit_spouse", year)
    )
    joint = person.tax_unit.any(spouse) & person.tax_unit.any(child)
    required |= (
        unit.any(child) & joint & person("is_tax_unit_head_or_spouse", year) & ~child
    )
    # A separate filer with no child on their return might be a parent
    # or another relative (8.102.400.10 and .11(B) NMAC). Keep the
    # supplied roster until a link, count or membership settles their role.
    unknown = (
        ~entered
        & ~required
        & ~child
        & person("is_tax_unit_head", year)
        & ~person.tax_unit.any(child)
        & (person("own_children_in_household", year) == 0)
    )
    incomplete = unit.any(member & ~child) & unit.any(unknown)
    # A home without any entry keeps everybody in an ordinary group.
    ordinary = ~unit("nm_works_pregnancy_only", period)
    unentered = where(unit.any(entered), required & ~on_ssi & ~incomplete, ordinary)
    return member | (~entered & unentered)


def keeps_roster_place(person, period, eligible):
    """A noncitizen with income who may be a parent or another relative.

    A share of a parent's income counts, 8.102.520.13(A)(3) NMAC. Another
    relative's does not when a parent lives in the home, 8.102.400.11(B) NMAC.
    The roster's treatment stays until an entry shows which one this is.
    """
    year = period.this_year
    child = person("nm_works_dependent_child_eligible", period) | (
        person("age_in_month", period) < 18
    )
    filer = person("is_tax_unit_head_or_spouse", year)
    shown = parents_in_unit(person, year, child) | (
        filer & ~child & person.tax_unit.any(child)
    )
    shown |= parent_by_count(person, period)
    has_income = (person("nm_works_earned_income_person", period) != 0) | (
        person("tanf_gross_unearned_income", period) != 0
    )
    other_adult = person.spm_unit.sum(~child) > 1
    return ~eligible & ~child & ~shown & other_adult & has_income


def ineligible_noncitizen(person, period, parameters):
    """Someone whom only their status keeps out, 8.102.520.13(A)(3) NMAC."""
    year = period.this_year
    eligible = has_eligible_status(person, year, parameters)
    case = case_member(person, period)
    # The roster already leaves out some undocumented siblings and parents.
    child = person("nm_works_dependent_child_eligible", period)
    parent = parents_in_unit(person, year, child & (case | ~eligible))
    parent |= person.spm_unit.any(child & (case | ~eligible)) & parent_by_count(
        person, period
    )
    out = ~eligible & ~keeps_roster_place(person, period, eligible)
    return out & (case | child | parent)


def support_through_noncitizen(person, period, parameters):
    """Child support that an ineligible noncitizen receives.

    It belongs to the children's group, 8.102.520.8(F)(3) NMAC.
    """
    support = min_(
        person("child_support_received", period),
        max_(person("tanf_gross_unearned_income", period), 0),
    )
    return where(ineligible_noncitizen(person, period, parameters), support, 0)


class nm_works_eligible_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Eligible member of the New Mexico Works benefit group"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.400.8",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.410.10",
    )
    documentation = (
        "A person in nm_works_benefit_group_member who is a citizen or a "
        "qualified noncitizen. The payment is for these people, and their "
        "income counts. For others whom only their status keeps out, see "
        "nm_works_countable_income. A noncitizen with income beside a child's "
        "parent keeps the whole case roster unchanged while their relationship "
        "is unclear. An own-child count can identify a parent of one child "
        "or one or two adults who each report all the children. Enter "
        "parent_1_id and parent_2_id for the child, or "
        "nm_works_benefit_group_member for everybody in the home, to settle it."
    )

    def formula(person, period, parameters):
        eligible = has_eligible_status(person, period.this_year, parameters)
        unresolved = person.spm_unit.any(keeps_roster_place(person, period, eligible))
        return case_member(person, period) & (eligible | unresolved)
