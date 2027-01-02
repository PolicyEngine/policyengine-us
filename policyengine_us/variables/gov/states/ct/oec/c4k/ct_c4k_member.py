from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)

# This age gap is an assumption for missing parent entries, not a program rule.
CO_PARENT_AGE_GAP = 16


class ct_c4k_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Member of the Connecticut Care 4 Kids family"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-03"

    def formula(person, period, parameters):
        # Assessments may precede the first year with a recorded state.
        year = period.this_year
        age = person("age", year)
        minor = age < 18
        dependent = person("is_tax_unit_dependent", year)
        # A separate return alone says nothing about the relationship.
        # Require a parent in this same assistance unit for a separate filer.
        units = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        linked = ((first >= 0) & (units[first] == units)) | (
            (second >= 0) & (units[second] == units)
        )
        # Filing alone or jointly with a spouse does not turn a linked
        # adult child into a parent of the minor in another return.
        couple = person.tax_unit.any(person("is_tax_unit_spouse", year)) & (
            person.tax_unit.nb_persons() == 2
        )
        # Without a named parent a minor could belong to the head or couple.
        all_named = ~person.spm_unit.any(minor & ~has_parent_ids(person, year))
        linked_couple = couple & person.tax_unit.any(linked) & all_named
        single = linked & (person.tax_unit.nb_persons() == 1)
        household_head = person("is_household_head", year)
        separate_child = (single & (~household_head | all_named)) | linked_couple
        # An inferred tax role alone cannot identify a family in an
        # adult-only unit, including a prior year with missing child ages.
        grown = ~minor & (dependent | separate_child) & person.spm_unit.any(minor)
        if not np.any(grown):
            return ~grown

        # Missing ages default to 40. Check each person's own entry when
        # one sibling has an age for the assessment year and another does not.
        if np.any(grown & (age == 40)):
            simulation = person.simulation
            situation = (
                simulation.situation_input
                or getattr(simulation, "_ltss_builder_input", None)
                or {}
            )
            people = situation.get("people", {})
            for index in np.flatnonzero(grown & (age == 40)):
                record = people.get(person.ids[index])
                if record is None:
                    continue
                ages = record.get("age", {})
                if (
                    isinstance(ages, dict)
                    and str(year) not in ages
                    and year.start.year not in ages
                ):
                    grown[index] = False

        # A direct is_parent input elsewhere can mask inferred parents.
        parent = (
            person("is_parent", year)
            | (linked_child_count(person, year) > 0)
            | (person("own_children_in_household", year) > 0)
        )
        spouse = person("is_tax_unit_spouse", year) | (
            person.marital_unit.nb_persons() > 1
        )
        cash_member = person.spm_unit("is_tanf_enrolled", period) & person(
            "ct_tfa_member", period
        )
        # A dependent near the filer's age may be the child's second parent. The same
        # entries fit a brother or sister, so the adult counts until each child names
        # two parents.
        head = person("is_tax_unit_head", year)
        years_apart = np.abs(age - person.tax_unit.max(age * head))
        open_slot = minor & (
            (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
        )
        may_be_parent = (
            dependent
            & ~linked
            & (years_apart < CO_PARENT_AGE_GAP)
            & person.spm_unit.any(open_slot)
        )
        protected = (
            parent
            | may_be_parent
            | (linked_couple & person.tax_unit.any(parent))
            | (spouse & ~linked_couple)
            | cash_member
            | (household_head & ~separate_child)
            | (person("is_tax_unit_head", year) & ~separate_child)
            | person("ct_c4k_child_in_care", period)
        )
        return ~grown | protected
