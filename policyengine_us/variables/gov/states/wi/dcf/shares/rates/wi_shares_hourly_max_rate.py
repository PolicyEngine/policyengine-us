from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.shares.rates.wi_shares_provider_type import (
    WISharesProviderType,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class wi_shares_hourly_max_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Wisconsin Shares hourly maximum rate"
    definition_period = MONTH
    defined_for = "wi_shares_eligible_child"
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=156",
        "https://dcf.wisconsin.gov/files/wishares/pdf/max-rates-statewide.pdf#page=26",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/III/155/6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dcf.shares.rates
        age_group = person("wi_shares_age_group", period)
        # Use Wisconsin's first county for missing or invalid entries and other states.
        county = entered_county_str(person.household, period)
        in_wi = person.household("state_code_str", period) == "WI"
        safe_county = where(in_wi & (county != "UNKNOWN"), county, "ADAMS_COUNTY_WI")
        licensed_group_rate = p.licensed_group.hourly[age_group][safe_county]
        licensed_family_rate = p.licensed_family.hourly[age_group][safe_county]
        # Certified hourly maximums are 90% of the licensed family hourly
        # maximum (Section 18.5.1), rounded to the nearest cent in the January
        # 2022 schedule and up to the cent from October 2025. The cents value
        # is rounded to two decimals first so float noise cannot flip either
        # result.
        certified_cents = np.round(
            licensed_family_rate * p.certified_licensed_rate_ratio * 100, 2
        )
        if p.certified_rate_rounds_up:
            certified_rate = np.ceil(certified_cents) / 100
        else:
            certified_rate = np.floor(certified_cents + 0.5) / 100
        provider_type = person("wi_shares_provider_type", period)
        return select(
            [
                provider_type == WISharesProviderType.LICENSED_GROUP,
                provider_type == WISharesProviderType.LICENSED_FAMILY,
                provider_type == WISharesProviderType.CERTIFIED,
            ],
            [licensed_group_rate, licensed_family_rate, certified_rate],
        )
