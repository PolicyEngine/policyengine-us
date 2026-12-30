from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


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
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        adult = person("is_adult", year)
        with_parent = ((first >= 0) & adult[first] & (unit[first] == unit)) | (
            (second >= 0) & adult[second] & (unit[second] == unit)
        )
        p = parameters(period).gov.states.md.tca.income
        student_child = (
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
            & (person("age", year) < p.child_student_age_limit)
        )
        # Keep a filer responsible for a minor even without a second link.
        caretaker = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
            person("is_child", year)
        )
        return (
            with_parent
            & adult
            & ~student_child
            & ~person("is_parent", year)
            & ~caretaker
            & ~person("is_pregnant", year)
        )
