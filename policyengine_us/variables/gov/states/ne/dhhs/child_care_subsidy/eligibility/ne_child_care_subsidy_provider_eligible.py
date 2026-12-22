from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_rate_unit import (
    NEChildCareSubsidyRateUnit,
)


class ne_child_care_subsidy_provider_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy provider conditions met"
    defined_for = "ne_child_care_subsidy_eligible_child"
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=17",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=23",
        "https://dhhs.ne.gov/Child%20Care%20Documents/Rate%20Structure%20Frequently%20Asked%20Questions%20%28FAQ%29.pdf#page=1",
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=57",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        provider = person("ne_child_care_subsidy_provider_type", period)
        rate_unit = person("ne_child_care_subsidy_rate_unit", period)
        in_home = provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME
        special_needs = person("ne_dhhs_has_special_needs", period.this_year)
        members = person.spm_unit.members
        # 392 NAC 2-014.01(C) counts the family's "children in care", whichever
        # provider or immigration status each one has.
        children_in_care = (
            members("ne_child_care_subsidy_eligible_child", period)
            | members("ne_child_care_subsidy_age_eligible", period)
        ) & (
            members("ne_child_care_subsidy_provider_type", period)
            != NEChildCareSubsidyProviderType.NONE
        )
        enough_children = (
            person.spm_unit.sum(children_in_care) >= p.provider.in_home_min_children
        )
        nontraditional_hours = person(
            "ne_child_care_subsidy_verified_nontraditional_hours", period
        )
        in_home_condition = (
            ~in_home | special_needs | enough_children | nontraditional_hours
        )
        daily_unit = (
            (rate_unit == NEChildCareSubsidyRateUnit.PARTIAL_DAY)
            | (rate_unit == NEChildCareSubsidyRateUnit.FULL_DAY)
            | (rate_unit == NEChildCareSubsidyRateUnit.FULL_PLUS_PARTIAL)
        )
        unit_compatible = where(
            in_home,
            rate_unit == NEChildCareSubsidyRateUnit.HOUR,
            daily_unit,
        )
        # 392 NAC 2-014 and 2-014.01 govern provider approval. Under 3-004.02,
        # billing units follow enrollment. The DHHS FAQ confirms centers could
        # bill hourly before July 2023. Only the matrix prices care by unit.
        # The historical payment uses billed charges less the fee.
        return (
            (provider != NEChildCareSubsidyProviderType.NONE)
            & where(p.provider_rate_model_in_effect, unit_compatible, True)
            & in_home_condition
        )
