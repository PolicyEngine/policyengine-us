from policyengine_us.model_api import *


class me_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Maine TANF assistance group"
    definition_period = MONTH
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=87",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        return np.ones(person.count, dtype=bool)

    def formula_2019_10_01(person, period, parameters):
        # Rule 118A, II F(1)(c) and Rule 124A, II F(1)(a). The child-only
        # chart starts in October 2019. A resident sibling can be an adult.
        return ~(
            ~person("is_citizen_or_legal_immigrant", period.this_year)
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | person("me_tanf_excluded_from_assistance_group", period)
        )


def counts_income(person, period):
    """Rule 120A, IV C and E(4): retain the existing spouse deeming proxy."""
    member = person("me_tanf_is_assistance_unit_member", period)
    if np.all(member):
        return member
    adult = person("age", period.this_year) >= 18
    couple = person.marital_unit
    deemed = (
        person("me_tanf_excluded_from_assistance_group", period)
        & ~person("receives_ssi", period)
        & (person("ssi", period) <= 0)
        & adult
        & (couple.nb_persons() == 2)
        & couple.any(member & adult)
    )
    return member | deemed
