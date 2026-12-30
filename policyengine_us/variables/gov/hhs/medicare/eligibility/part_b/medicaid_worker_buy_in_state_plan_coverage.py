from policyengine_us.model_api import *


class medicaid_worker_buy_in_state_plan_coverage(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "State-plan authority for the Medicaid worker buy-in"
    documentation = (
        "Applies to the shared worker schedules. Report true for a verified "
        "state-plan group where the default is uncertain, or false for a "
        "demonstration-only expansion. Entitlement, purchase and the state "
        "buy-in agreement are tested separately."
    )
    reference = (
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=37",
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_A_ii",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        p = parameters(period).gov.hhs.medicare.part_b.buy_in
        verified = p.worker_state_plan[state].astype(bool)
        # The documented New Jersey basis is clause (XV). For an
        # expansion beyond that group, require a separate determination.
        if (verified & (state == "NJ")).any():
            within_basic_group = (
                person("monthly_age", period) < p.worker_twwiia_age_limit
            )
            verified = verified & ((state != "NJ") | within_basic_group)
        return verified
