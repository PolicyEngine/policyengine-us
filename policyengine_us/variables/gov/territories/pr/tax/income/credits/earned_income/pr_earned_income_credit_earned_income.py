from policyengine_us.model_api import *


class pr_earned_income_credit_earned_income(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Earned gross income for the Puerto Rico earned income credit"
    definition_period = YEAR
    reference = "https://hacienda.pr.gov/sites/default/files/schedule_ct_rev._jul_5_23_informative_-_instructions.pdf#page=1"
    defined_for = StateCode.PR

    def formula(person, period, parameters):
        p = parameters(period).gov.territories.pr.tax.income.credits.earned_income
        other_income = add(person, period, p.other_income_sources)
        return person("pr_gross_income_person", period) - other_income
