from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    spouse_in_unit,
)


class me_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Maine TANF assistance group"
    definition_period = MONTH
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=33",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        return np.ones(person.count, dtype=bool)

    def formula_2019_10_01(person, period, parameters):
        # Rule 124A II F(1)(a). Receipt can be reported even with a zero award.
        return ~(
            person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | person("me_tanf_excluded_from_assistance_group", period)
        )


def counts_income(person, period):
    """Rule 120A IV C and E(4) also count an excluded non-SSI spouse."""
    member = person("me_tanf_is_assistance_unit_member", period)
    excluded = person("me_tanf_excluded_from_assistance_group", period)
    if not np.any(excluded & ~member):
        return member

    # Deem only between a head and spouse on the same return in this home.
    return member | (
        excluded
        & ~person("receives_ssi", period)
        & (person("ssi", period) <= 0)
        & spouse_in_unit(person, period, member)
    )
