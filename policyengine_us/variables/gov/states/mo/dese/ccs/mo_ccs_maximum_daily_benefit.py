from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.mo_ccs_provider_type import (
    MOCCSProviderType,
)


def short_visit(person, period, parameters):
    # Zero is also the default when the duration is unknown.
    hours = person("childcare_hours_per_day", period.this_year)
    minimum = parameters(period).gov.states.mo.dese.ccs.time_category.minimum_hours
    return (hours > 0) & (hours < minimum)


class mo_ccs_maximum_daily_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Missouri Child Care Subsidy maximum daily benefit per child"
    definition_period = MONTH
    defined_for = "mo_ccs_eligible_child"
    reference = (
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/file/2024/11/2024%20Child%20Care%20Subsidy%20Rates%20revised.xlsx",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/file/2025/12/2025%20Rates%20Held%20Harmless%202.0.xlsx",
        "https://oa.mo.gov/sites/default/files/FY_2026_DESE_Gov_Rec_Programs_Book.pdf#page=353",
        "https://oa.mo.gov/sites/default/files/FY_2026_DESE_Gov_Rec_Programs_Book.pdf#page=354",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs.rates
        age_group = person("mo_ccs_age_group", period)
        time_category = person("mo_ccs_time_category", period)
        provider_type = person("mo_ccs_provider_type", period)

        # Both schedules are the daytime rates. Evening and weekend rates
        # (+15%) and the differentials for accreditation (+20%) and for high
        # subsidy enrollment (+30%) are not modeled.
        if p.msa.in_effect:
            # Before October 2025: 19 regions. Half- and part-time rates are
            # fixed shares of the full-time rate.
            msa = person.household("mo_ccs_msa", period.this_year)
            time_share = p.msa.time_share[time_category]
            base = p.msa.base[provider_type][msa][age_group] * time_share
            protective_services_rate = (
                p.msa.protective_services[provider_type][msa][age_group] * time_share
            )
        else:
            region = person.household("mo_ccs_region", period.this_year)
            provider_types = [
                provider_type == MOCCSProviderType.REGISTERED_CENTER,
                provider_type == MOCCSProviderType.SIX_OR_FEWER,
                provider_type == MOCCSProviderType.LICENSED_CENTER,
                provider_type == MOCCSProviderType.LICENSED_FAMILY_HOME,
                provider_type == MOCCSProviderType.GROUP_HOME,
            ]
            schedules = [
                p.registered_center,
                p.six_or_fewer,
                p.licensed_center,
                p.licensed_family_home,
                p.group_home,
            ]
            base = select(
                provider_types,
                [s.base[region][age_group][time_category] for s in schedules],
            )
            # Continuing providers keep a September 2025 rate that is higher.
            # Compare the same care under both schedules: the base rate before
            # any enhancement, and the published protective-services rate.
            continuing = person("mo_ccs_continuing_provider", period)
            september = parameters("2025-09-01").gov.states.mo.dese.ccs.rates.msa
            msa = person.household("mo_ccs_msa", period.this_year)
            time_share = september.time_share[time_category]
            prior_base = september.base[provider_type][msa][age_group] * time_share
            base = where(continuing, max_(prior_base, base), base)
            protective_services_rate = select(
                provider_types,
                [
                    s.protective_services[region][age_group][time_category]
                    for s in schedules
                ],
            )
            prior_protective_services_rate = (
                september.protective_services[provider_type][msa][age_group]
                * time_share
            )
            protective_services_rate = where(
                continuing,
                max_(prior_protective_services_rate, protective_services_rate),
                protective_services_rate,
            )

        # The workbooks' "PS" columns are for children in protective services.
        # They already include the 25% special-needs enhancement, which these
        # children get under 5 CSR 25-200.050(11)(D). Other children with
        # special needs get the same enhancement on the ordinary base rate. In
        # four cells the published PS rate is below that amount; protective
        # services still get the published rate.
        is_protective = person("mo_ccs_protective_services", period)
        is_special_needs = person("mo_ccs_special_needs", period)
        base_rate = base * (1 + p.special_needs_enhancement * is_special_needs)
        rate = where(is_protective, protective_services_rate, base_rate)
        return where(short_visit(person, period, parameters), 0, rate)
