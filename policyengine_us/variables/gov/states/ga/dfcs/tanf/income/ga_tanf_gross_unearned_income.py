from policyengine_us.model_api import *


class ga_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross countable unearned income"
    unit = USD
    definition_period = MONTH
    # PDF pages 263, 265
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=263"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        return person("tanf_gross_unearned_income", period)

    def formula_2025_02_01(person, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.sources
        return add(person, period, p.unearned)
