from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
    linked_child_count,
)


def _reports_unit_children(person, period, child, parent):
    """Whether an adult's own-child count can only mean the unit's children.

    A parent who files apart from the child has no tax unit in common with
    them. Their own_children_in_household still shows they are a parent. It
    means the children needing care when no parent id explains it, nobody in
    the adult's own tax unit could be the child, and all of the unit's
    children are in one tax unit. The count can include a grown child, so a
    grandparent who reports one is taken for a parent unless ids explain it.
    """
    year = period.this_year
    age = person("age", year)
    is_adult = person("is_adult", year)
    unexplained = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    could_be_child = child | ~is_adult | person("is_tax_unit_dependent", year)
    # Compare ages so that an adult who is a dependent does not rule
    # themselves out, and the parent who claims them is not their child.
    youngest = person.tax_unit.min(where(could_be_child, age, np.inf))
    candidate = is_adult & unexplained & (youngest >= age)

    # Two families can share a unit. Then the count could mean either's child.
    unit_child = (child | ~is_adult) & ~candidate
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    one_tax_unit = person.spm_unit.min(
        where(unit_child, tax_unit, np.inf)
    ) == person.spm_unit.max(where(unit_child, tax_unit, -np.inf))

    # A child has room for this parent if an id is missing and the parents
    # already found are not a married couple.
    missing_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    has_room = person.spm_unit.any(child & ~candidate & missing_id)
    married_parent = parent & (
        _ssi_couple_total(person, year, np.ones(person.count)) > 1
    )
    return candidate & one_tax_unit & has_room & ~person.spm_unit.any(married_parent)


class ky_ccap_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky CCAP caretaker for the income and activity tests"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3, 5, 7
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        year = period.this_year
        role = person("ky_ccap_is_applicant_or_responsible_adult", period)
        child = person("ky_ccap_eligible_child", period)
        # Section 1(1), (11), (28): a dependent can be the child's parent.
        # Use parent links or own-child counts before estimating from tax roles.
        parent = is_parent_of_any(person, year, child)
        known = (role == 1) | ((role == -1) & parent)

        # Without a known caregiver, adults in the child's tax unit may be
        # applying, including a dependent parent. This can include nonparents.
        # Keep the tax-role estimate for standalone units without eligible children.
        filer = person("is_tax_unit_head_or_spouse", year)
        fallback = where(
            person.spm_unit.any(child),
            person.tax_unit.any(child) & (filer | person("is_adult", year)),
            filer,
        )
        # Section 1(28): the spouse of either kind of caregiver at home counts
        # too, even when filing separately. Someone reported not to be a
        # caregiver does not bring in a spouse. An eligible child who neither
        # heads a tax unit nor is a spouse in one does not bring in their own
        # spouse and, if under 18, is not taken as the caregiver's spouse.
        # An inferred marital unit can pair a parent with their adult child.
        # The co-resident spouse calculation rules out those parent links.
        not_only_child = ~child | filer
        can_be_spouse = not_only_child | person("is_adult", year)
        known_or_spouse = known | (
            (_ssi_couple_total(person, year, known) > 0) & can_be_spouse
        )
        presumed = fallback & (role == -1) & not_only_child
        presumed_spouse = (
            _ssi_couple_total(person, year, presumed) > 0
        ) & can_be_spouse
        estimated = where(
            person.spm_unit.any(known), known_or_spouse, fallback | presumed_spouse
        )
        # Section 1(28): the child's other parent at home counts without being
        # married to the applicant. Add them, and their spouse, to the
        # caregivers above, so they never replace the adults in the child's
        # tax unit.
        resident = _reports_unit_children(person, period, child, parent) & (role != 0)
        resident_or_spouse = resident | (
            (_ssi_couple_total(person, year, resident) > 0) & can_be_spouse
        )
        return where(role == -1, estimated | resident_or_spouse, role == 1)
