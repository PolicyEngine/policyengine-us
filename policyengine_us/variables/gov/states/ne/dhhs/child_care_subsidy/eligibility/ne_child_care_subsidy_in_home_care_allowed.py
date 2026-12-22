from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)


class ne_child_care_subsidy_in_home_care_allowed(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy allows in-home care for the child"
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=17",
        # PDF pages 57, 65 and 71
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=57",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        special_needs = person("ne_dhhs_has_special_needs", period.this_year)
        nontraditional_hours = person.spm_unit(
            "ne_child_care_subsidy_nontraditional_hours", period
        )
        # 392 NAC 2-014.01(C) counts the "children in care", with any provider.
        # 1-001.04(A) defines child care by the child's age and special need, so
        # a child who fails only the immigration test counts. 2-006 makes a minor
        # parent the head of the family, so a parent never counts.
        age = person("age", period.this_year)
        in_care_ages = (age < p.age_threshold.base + 1) | (
            special_needs & (age < p.age_threshold.special_needs + 1)
        )
        child_in_care = (
            in_care_ages & person("ne_child_care_subsidy_family_eligible_child", period)
        ) | person("ne_child_care_subsidy_eligible_child", period)
        has_provider = (
            person("ne_child_care_subsidy_provider_type", period)
            != NEChildCareSubsidyProviderType.NONE
        )
        children_in_care = person.spm_unit.sum(
            child_in_care & has_provider & ~person("is_parent", period.this_year)
        )
        return (
            special_needs
            | nontraditional_hours
            | (children_in_care >= p.provider.in_home_min_children)
        )
