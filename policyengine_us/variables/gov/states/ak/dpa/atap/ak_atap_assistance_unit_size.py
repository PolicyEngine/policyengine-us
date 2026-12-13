from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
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
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-II/part-260/subpart-A/section-260.30",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # Use the TANF age test. Pregnancy alone also qualifies an adult
        # for demographic eligibility but does not make her a child.
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        child = person("age", year) < where(student, p.student, p.non_student)
        children = spm_unit.sum(child)

        # If no parent of a qualifying child is identified, use the same
        # caretaker proxy as the ATAP childcare deduction.
        identified_parent = is_parent_of_any(person, year, child)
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
