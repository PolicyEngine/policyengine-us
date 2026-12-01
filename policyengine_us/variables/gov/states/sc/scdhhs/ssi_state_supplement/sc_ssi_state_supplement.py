from policyengine_us.model_api import *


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
        countable_income = person("sc_ssi_state_supplement_countable_income", period)
        ssi = person("ssi", period)
        # MPPM 403.05.03B caps ordinary payments even when SSI is zero.
        # The SSI application month and specified recoupments are unmodeled.
        ordinary_cap = net_income_limit - gov.ssa.ssi.amount.individual
        need = net_income_limit - countable_income - ssi
        return max_(0, min_(need, ordinary_cap))
