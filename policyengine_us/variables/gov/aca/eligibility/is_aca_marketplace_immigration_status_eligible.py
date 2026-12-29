from policyengine_us.model_api import *


class is_aca_marketplace_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person's immigration status allows buying an ACA Marketplace plan"
    definition_period = YEAR
    documentation = (
        "Whether the person's immigration status allows buying a Marketplace "
        "plan, with or without the premium tax credit, under the rules in "
        "effect at the start of the annual calculation period. From 2027 the "
        "credit is open to fewer statuses "
        "(is_aca_ptc_immigration_status_eligible). Everyone lawfully present "
        "may still buy a plan at full price."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/45/155.305#a_1",
        "https://www.cms.gov/files/document/guidance-noncitizen-eligibility-aptc-csr-plan-year-2027.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.aca
        immigration_status_str = person("immigration_status", period).decode_to_str()
        ineligible = np.isin(
            immigration_status_str, p.marketplace_ineligible_immigration_statuses
        )
        # Kansas v. United States blocked the 2024 DACA rule in 19 states.
        daca_ineligible_states = p.daca_ineligible_states
        if daca_ineligible_states:
            state_code = person.household("state_code_str", period)
            ineligible |= (immigration_status_str == "DACA") & np.isin(
                state_code, daca_ineligible_states
            )
        # Section 1332 waives the pending asylum test for plan purchases
        # in participating states. Federal credit eligibility is separate.
        waiver = np.isin(
            person.household("state_code_str", period),
            p.marketplace_immigration_waiver_states,
        )
        return ~ineligible & (
            waiver | person("meets_aca_pending_asylum_requirements", period)
        )
