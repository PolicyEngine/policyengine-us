from policyengine_us.model_api import *


class tx_ceap_vulnerable_household(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CEAP household has a Vulnerable Population member"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        # 10 TAC 6.2(22)(B) Elderly Person, (46) Person with a Disability,
        # (67) Unqualified Alien and (69) Vulnerable Populations.
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-2",
        # 10 TAC 6.309(d): Unqualified Aliens do not confer the status.
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-309",
        "https://liheapch.acf.gov/docs/2027/state-plans/TX_Plan_2027.pdf#page=10",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.vulnerable
        person = spm_unit.members
        age = person("age", period)
        elderly = age >= p.elderly_age_threshold
        # "A Child at or below the age of five" (10 TAC 6.2(69)) covers
        # every age before the sixth birthday.
        young_child = age < p.young_child_age_threshold
        disabled = person("is_disabled", period)
        # 10 TAC 6.309(d): the household does not have Vulnerable Population
        # status if the only members with that status are Unqualified Aliens
        # (persons who are not U.S. Citizens, U.S. Nationals or Qualified
        # Aliens, 10 TAC 6.2(67)).
        qualified = person("is_citizen_or_legal_immigrant", period)
        return spm_unit.any((elderly | young_child | disabled) & qualified)
