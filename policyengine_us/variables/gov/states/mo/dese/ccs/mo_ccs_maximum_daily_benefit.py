from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.mo_ccs_provider_type import (
    MOCCSProviderType,
)
from policyengine_us.variables.gov.states.mo.dese.ccs.mo_ccs_time_category import (
    MOCCSTimeCategory,
)


class mo_ccs_maximum_daily_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Missouri Child Care Subsidy maximum daily benefit per child"
    definition_period = MONTH
    defined_for = "mo_ccs_eligible_child"
    documentation = (
        "Uses the FY2025 19-region daytime full-day income-maintenance "
        "schedule for registered centers from July 2024 through September "
        "2025. Other historical time categories, custody rates and "
        "pre-July 2024 rates retain the existing fallback pending verification."
    )
    reference = (
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/file/2025/12/2025%20Rates%20Held%20Harmless%202.0.xlsx",
        # PDF pages 10-17: FY2025 county regions and full-day rates.
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/02/2024_MO_DESE_MRS_Report_FINAL_0.pdf#page=10",
        "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees",
        "https://oa.mo.gov/sites/default/files/FY_2026_DESE_Gov_Rec_Programs_Book.pdf#page=354",
        "https://revisor.mo.gov/main/Info.aspx?doc=2024SessionLaws.pdf#page=42",
        "https://revisor.mo.gov/main/Info.aspx?doc=2025SessionLaws.pdf#page=60",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs
        region = person.household("mo_ccs_region", period.this_year)
        age_group = person("mo_ccs_age_group", period)
        time_category = person("mo_ccs_time_category", period)
        provider_type = person("mo_ccs_provider_type", period)

        rates = p.rates
        # We model only Missouri's daytime rate schedule (the rates workbook's
        # "Daytime Rates 2025" sheet). The separate evening/weekend (EW) rate
        # schedule for nontraditional-hours care is not modeled at the moment.
        # The existing five-region lookup uses the workbook's special_needs
        # (PS market rate plus 25%) column for children with special needs
        # (5 CSR 25-200.050(11)), and the base column otherwise.
        # The non-traditional-hours (+15%), accreditation (+20%),
        # and high-subsidy-enrollment (+30%) differentials are not modeled.
        is_special_needs = person("mo_ccs_special_needs", period)

        def provider_rate(provider):
            base = provider.base[region][age_group][time_category]
            special_needs = provider.special_needs[region][age_group][time_category]
            return where(is_special_needs, special_needs, base)

        registered = rates.registered_center
        registered_rate = provider_rate(registered)
        if registered.fy25_full_time_base_in_effect:
            # DESE's 2024 survey (Tables 4-7) identifies nineteen regions,
            # replaced by the five-region schedule for October 2025 services.
            county = person.household("county_str", period.this_year)
            counties = p.region.fy25_counties
            multiplier = (
                1 + is_special_needs * registered.fy25_special_needs_differential
            )
            historical_rate = select(
                [np.isin(county, counties[msa]) for msa in counties],
                [
                    registered.fy25_full_time_base[msa][age_group] * multiplier
                    for msa in counties
                ],
                default=registered_rate,
            )
            # FY25/FY26 HB 2, section 2.370, separately sets a market-rate
            # floor for children in the Children's Division's legal custody.
            # Retain the existing fallback for foster care, shorter days and
            # unknown counties because their historical rates are unverified.
            in_custody = person("is_in_foster_care", period)
            registered_rate = where(
                (time_category == MOCCSTimeCategory.FULL_TIME) & ~in_custody,
                historical_rate,
                registered_rate,
            )

        return select(
            [
                provider_type == MOCCSProviderType.REGISTERED_CENTER,
                provider_type == MOCCSProviderType.SIX_OR_FEWER,
                provider_type == MOCCSProviderType.LICENSED_CENTER,
                provider_type == MOCCSProviderType.LICENSED_FAMILY_HOME,
                provider_type == MOCCSProviderType.GROUP_HOME,
            ],
            [
                registered_rate,
                provider_rate(rates.six_or_fewer),
                provider_rate(rates.licensed_center),
                provider_rate(rates.licensed_family_home),
                provider_rate(rates.group_home),
            ],
        )
