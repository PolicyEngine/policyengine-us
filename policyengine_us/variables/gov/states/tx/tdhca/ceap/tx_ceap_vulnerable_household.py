from policyengine_us.model_api import *


class tx_ceap_vulnerable_household(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CEAP household has a Vulnerable Population member"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        # 10 TAC 6.2(22)(B) Elderly Person, (46) Person with a Disability,
        # and Vulnerable Populations.
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-2",
        "https://liheapch.acf.gov/docs/2027/state-plans/TX_Plan_2027.pdf#page=10",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.vulnerable
        person = spm_unit.members
        age = person("age", period)
        elderly = age >= p.elderly_age_threshold
        young_child = age <= p.young_child_age_threshold
        disabled = person("is_disabled", period)
        return spm_unit.any(elderly | young_child | disabled)
