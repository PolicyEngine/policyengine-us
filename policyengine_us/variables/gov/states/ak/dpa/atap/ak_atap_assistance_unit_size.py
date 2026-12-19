from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
    unlinked_parent,
)


class ak_atap_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Alaska ATAP assistance unit size"
    definition_period = MONTH
    reference = (
        "https://health.alaska.gov/en/services/alaska-temporary-assistance/",
        # PDF pages 2-3
        "http://dpaweb.hss.state.ak.us/POLICY/PDF/TA-Standards.pdf#page=2",
        "https://www.ecfr.gov/current/title-45/section-260.30",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # Use the TANF age test. Pregnancy alone also qualifies an adult
        # for demographic eligibility but does not make her a child.
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        age_eligible_child = person("age", year) < where(
            student, p.student, p.non_student
        )
        # Resolve known parental roles before counting qualifying children so
        # an 18-year-old secondary-school student who is a parent is counted
        # as a parent rather than an additional child.
        unlinked = unlinked_parent(person, year)
        has_open_parent_slot = (person("parent_1_id", year) == 0) | (
            person("parent_2_id", year) == 0
        )
        known_parent = (linked_child_count(person, year, age_eligible_child) > 0) | (
            unlinked
            & (person.tax_unit.sum(age_eligible_child & has_open_parent_slot) > 0)
        )
        child = age_eligible_child & ~known_parent
        children = spm_unit.sum(child)

        # Identify parents of qualifying children, keeping unlinked parents
        # when a qualifying child still has an omitted parent ID slot.
        identified_parent = (linked_child_count(person, year, child) > 0) | (
            unlinked & (person.tax_unit.sum(child & has_open_parent_slot) > 0)
        )
        parent = ~child & where(
            person.spm_unit.any(identified_parent),
            identified_parent,
            person("is_tax_unit_head_or_spouse", year),
        )
        # Approximate inability to work full time with the available indicators.
        incapacitated = person("is_incapable_of_self_care", year) | person(
            "is_permanently_and_totally_disabled", year
        )
        count_both_parents = (spm_unit.sum(parent) >= 2) & spm_unit.any(
            parent & incapacitated
        )

        # Only a pregnant person living alone uses the size-one standards.
        pregnant_alone = (spm_unit("spm_unit_size", year) == 1) & spm_unit.any(
            person("is_pregnant", period)
        )
        adult_included = (children > 0) & spm_unit.any(~child)
        return where(
            pregnant_alone,
            1,
            where(adult_included, children + 1 + count_both_parents, 0),
        )
