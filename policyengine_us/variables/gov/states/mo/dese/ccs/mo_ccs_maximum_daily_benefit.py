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
    reference = (
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/file/2025/12/2025%20Rates%20Held%20Harmless%202.0.xlsx",
        # PDF pages 10-17: earlier regions and FY25 full-day base rates.
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/02/2024_MO_DESE_MRS_Report_FINAL_0.pdf#page=10",
        "https://oa.mo.gov/sites/default/files/FY_2026_DESE_Gov_Rec_Programs_Book.pdf#page=354",
        "https://documents.house.mo.gov/billtracking/bills251/hlrbillspdf/0002H.06T.pdf#page=34",
    )
    documentation = (
        "For group-home income-maintenance benefits, the FY2025 full-day "
        "schedule uses the 19 earlier geographic regions from July 2024 "
        "until the October 2025 rate change. The FY2025 rates are carried "
        "forward through September 2025. The historical half-day, part-day "
        "and protective-services schedules are not yet modeled separately."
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
        # The non-traditional-hours (+15%), accreditation (+20%),
        # and high-subsidy-enrollment (+30%) differentials are not modeled.
        is_special_needs = person("mo_ccs_special_needs", period)

        def provider_rate(provider):
            base = provider.base[region][age_group][time_category]
            special_needs = provider.special_needs[region][age_group][time_category]
            return where(is_special_needs, special_needs, base)

        def group_home_rate(provider):
            base = provider.base[region][age_group][time_category]
            # The DESE market rate report (Tables 4-7) publishes the FY25
            # full-day base rates for 19 regions. Use the service month to
            # switch schedules; the current five regions do not distinguish
            # all of the earlier regions. Other historical time categories
            # remain unchanged until their rates are sourced.
            if provider.fy25_full_time_base_in_effect:
                county = person.household("county_str", period.this_year)
                counties = provider.fy25_region_counties
                historical_base = select(
                    [np.isin(county, counties[msa]) for msa in counties],
                    [provider.fy25_full_time_base[msa][age_group] for msa in counties],
                    default=base,
                )
                base = where(
                    time_category == MOCCSTimeCategory.FULL_TIME,
                    historical_base,
                    base,
                )

            # DESE's income-maintenance program enhances the applicable base
            # by 25% for special needs. The FY26 appropriation, HB 2 sec. 2.370,
            # separately provides market-rate payments for children in the
            # Children's Division's legal custody (proxied by foster care).
            in_custody = person("is_in_foster_care", period)
            protective_rate = provider.special_needs[region][age_group][time_category]
            income_maintenance_rate = base * (
                1 + is_special_needs * provider.special_needs_differential
            )
            return where(in_custody, protective_rate, income_maintenance_rate)

        return select(
            [
                provider_type == MOCCSProviderType.REGISTERED_CENTER,
                provider_type == MOCCSProviderType.SIX_OR_FEWER,
                provider_type == MOCCSProviderType.LICENSED_CENTER,
                provider_type == MOCCSProviderType.LICENSED_FAMILY_HOME,
                provider_type == MOCCSProviderType.GROUP_HOME,
            ],
            [
                provider_rate(rates.registered_center),
                provider_rate(rates.six_or_fewer),
                provider_rate(rates.licensed_center),
                provider_rate(rates.licensed_family_home),
                group_home_rate(rates.group_home),
            ],
        )
