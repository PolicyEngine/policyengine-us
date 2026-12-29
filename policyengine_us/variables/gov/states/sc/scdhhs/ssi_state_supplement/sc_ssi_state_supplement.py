from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    before_combined_limit,
)


class sc_ssi_state_supplement(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
    )
    defined_for = "sc_ssi_state_supplement_eligible"

    def formula(person, period, parameters):
        gov = parameters(period).gov
        net_income_limit = gov.states.sc.scdhhs.ssi_state_supplement.net_income_limit
        countable_income = before_combined_limit(
            person, period, "sc_ssi_state_supplement_countable_income"
        )
        ssi = person("ssi_before_combined_limit", period)
        # MPPM 403.05.03B caps ordinary payments even when SSI is zero.
        cap_exempt = person(
            "sc_ssi_state_supplement_ssi_application_month", period
        ) | person("sc_ssi_state_supplement_benefits_recouped", period)
        ordinary_cap = net_income_limit - gov.ssa.ssi.amount.individual
        need = net_income_limit - countable_income - ssi
        return max_(0, where(cap_exempt, need, min_(need, ordinary_cap)))
