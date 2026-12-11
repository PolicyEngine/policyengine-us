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
        "For licensed-center full-time daytime care, use the FY2025 "
        "19-region base-rate schedule from July 2024 until the October 2025 "
        "replacement, including the historical 25% special-needs enhancement. "
        "Historical half-time and part-time rates and other provider "
        "schedules are not yet verified; those retain the existing fallback."
    )
    reference = (
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/file/2025/12/2025%20Rates%20Held%20Harmless%202.0.xlsx",
        "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees",
        # PDF pages 10-17
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2025/02/2024_MO_DESE_MRS_Report_FINAL_0.pdf#page=10",
        "https://oa.mo.gov/sites/default/files/FY_2026_DESE_Gov_Rec_Programs_Book.pdf#page=354",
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
        # A child with special needs (5 CSR 25-200.050(11)) is reimbursed at the
        # special-needs rate (special_needs column); all other children use the
        # base column. Per the CCDF State Plan FFY 2025-2027 (secs. 2.3.2(d),
        # 4.3.3), special-needs children receive the market rate plus a 25% rate
        # differential. The non-traditional-hours (+15%), accreditation (+20%),
        # and high-subsidy-enrollment (+30%) differentials are not modeled.
        is_special_needs = person("mo_ccs_special_needs", period)

        def provider_rate(provider):
            base = provider.base[region][age_group][time_category]
            special_needs = provider.special_needs[region][age_group][time_category]
            return where(is_special_needs, special_needs, base)

        licensed_center_rate = provider_rate(rates.licensed_center)
        legacy = rates.legacy_licensed_center
        if legacy.in_effect:
            # DESE's FY2025 rate tables (Market Rate Survey, Tables 4-7)
            # distinguish 19 regions. Keep this schedule through September
            # 2025; DESE dates the five-region replacement to October services.
            legacy_region = person.household("mo_ccs_legacy_region", period)
            legacy_base = legacy.full_time_base[legacy_region][age_group]
            legacy_rate = legacy_base * (
                1 + is_special_needs * legacy.special_needs_differential
            )
            # Only full-time historical amounts are verified. Do not infer
            # shorter-day amounts from the full-time figures.
            licensed_center_rate = where(
                time_category == MOCCSTimeCategory.FULL_TIME,
                legacy_rate,
                licensed_center_rate,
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
                provider_rate(rates.registered_center),
                provider_rate(rates.six_or_fewer),
                licensed_center_rate,
                provider_rate(rates.licensed_family_home),
                provider_rate(rates.group_home),
            ],
        )
