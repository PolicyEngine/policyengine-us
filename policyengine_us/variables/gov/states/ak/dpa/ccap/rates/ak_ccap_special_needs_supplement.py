from policyengine_us.model_api import *


class ak_ccap_special_needs_supplement(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Alaska CCAP maximum special-needs (Alaska IN!) supplement per child"
    documentation = "Maximum allowable per-child special-needs supplement under 7 AAC 41.060 for eligible children under 13. Actual supplement amounts can be lower because the per-case CC51 authorization (a percentage between 0% and 100% of the authorized rate) is not observed."
    definition_period = MONTH
    defined_for = "ak_ccap_child_eligible"
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=858",
        "https://health.alaska.gov/en/services/alaska-inclusive-child-care/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ccap.special_needs
        age = person("age", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        has_dev_disability = person("ak_ccap_has_developmental_disability", period)
        # 7 AAC 41.060(a) limits Alaska IN! to children under 13.
        eligible_for_supplement = (is_disabled | has_dev_disability) & (
            age < p.age_limit
        )
        authorized = person("ak_ccap_authorized_rate_per_child", period)
        return eligible_for_supplement * authorized * (p.supplement_multiplier - 1)
