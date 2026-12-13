from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


class wa_eceap_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Railroad benefits counted by Washington ECEAP"
    reference = (
        # PDF page 44.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        # PDF pages 48-49.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
    documentation = (
        "Annual railroad benefits of an ECEAP child's parent or guardian in "
        "the income year, which can be the year before the application. The "
        "family may have lived in another state that year. A child below the "
        "ECEAP age limit in the income year identifies the parents and "
        "guardians. Supply income-year ages for a prior-year lookback: an "
        "omitted age defaults to 40, and a family with no child below the "
        "limit counts every adult's benefits, as does an income year before "
        "2024, when the age parameters start. Supply this amount directly when "
        "a legal guardianship or placement exception differs from the "
        "household relationships in the model."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        child = np.zeros(person.count, dtype=bool)
        # The age parameters start in 2024. An earlier income year has no age
        # rule to identify the child, so it counts every adult's benefits.
        if "age_limit" in p.birth_to_three_eceap:
            age = person("age", period)
            eceap_age = p.age_range.calc(age) | (age < p.birth_to_three_eceap.age_limit)
            child = eceap_age & ~person("is_in_foster_care", period.first_month)
        has_child = linked_child_count(person, period, child) > 0
        tax_unit_has_unlinked_child = (
            person.tax_unit.sum(child & ~has_parent_ids(person, period)) > 0
        )
        # Without links, use inferred caregivers in the child's tax unit.
        inferred_caregiver = (
            (
                possible_parent(person, period)
                | person("is_tax_unit_head_or_spouse", period)
            )
            & ~child
            & ~person("is_parent_of_filer_or_spouse", period)
        )
        parent_or_guardian = has_child | (
            tax_unit_has_unlinked_child & inferred_caregiver
        )
        # Without a child to identify the parents, count every adult's
        # benefits, as wa_eceap_family_income does for Social Security.
        family_has_child = person.spm_unit.any(child)
        counted = where(
            family_has_child, parent_or_guardian, ~person("is_child", period)
        )
        railroad = person("railroad_benefits_excluding_prior_lump_sums", period)
        return where(counted, railroad, 0)
