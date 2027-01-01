from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_unearned_income import (
    child_by_age_or_school,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)

TAX_UNIT_ROLES = (
    "is_tax_unit_head",
    "is_tax_unit_spouse",
    "is_tax_unit_head_or_spouse",
)


def roles_hidden(person, year):
    """Whether a role is entered for somebody, but for nobody in the tax unit."""
    hidden = person.filled_array(False)
    for role in TAX_UNIT_ROLES:
        if has_input_for_period(person.simulation, role, year):
            hidden = hidden | ~person.tax_unit.any(entered(person, role, year))
    return hidden


class md_tca_excluded_adult_child(Variable):
    value_type = bool
    entity = Person
    label = "Grown child outside the Maryland TCA assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.07.aspx",
    )

    # Follow the same manual revision as the unit size and earnings rules.
    def formula_2022_11(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov
        # An entry of is_adult, is_child, is_parent or a role in the tax unit
        # for one person reads as false for everybody without an entry. Ages,
        # parent links and child counts show the same facts.
        adult = person("age", year) >= p.hhs.tanf.cash.eligibility.age_limit.non_student
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        with_parent = ((first >= 0) & adult[first] & (unit[first] == unit)) | (
            (second >= 0) & adult[second] & (unit[second] == unit)
        )
        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        # Keep a filer responsible for a minor even without a second link, and
        # anybody who could be that filer while the roles are hidden.
        filer = person("is_tax_unit_head_or_spouse", year) | roles_hidden(person, year)
        caretaker = filer & person.tax_unit.any(person("is_child", year) | ~adult)
        return (
            with_parent
            & adult
            & ~child_by_age_or_school(person, year, p.states.md.tca.income)
            & ~parent
            & ~caretaker
            & ~person("is_pregnant", year)
        )
