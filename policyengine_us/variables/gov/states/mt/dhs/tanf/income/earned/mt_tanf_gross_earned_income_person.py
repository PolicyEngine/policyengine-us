from policyengine_us.model_api import *


class mt_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Montana Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    # PDF pages 2, 5
    reference = "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=2"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        return add(person, period, sources.earned)

    def formula_2023_02_01(person, period, parameters):
        earnings = mt_tanf_gross_earned_income_person.formula(
            person, period, parameters
        )
        in_secondary_school = person("is_in_secondary_school", period.this_year)
        eligible_child = person("mt_tanf_eligible_child", period)
        return where(in_secondary_school & eligible_child, 0, earnings)
