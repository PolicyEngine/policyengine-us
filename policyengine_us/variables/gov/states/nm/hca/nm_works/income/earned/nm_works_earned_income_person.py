from policyengine_us.model_api import *


class nm_works_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "New Mexico Works nonexempt earned income (person)"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2024_07_01(person, period, parameters):
        p = parameters(period).gov.states.nm.hca.nm_works.income
        age = person("age", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        exempt = (age < p.child_earned_income_exclusion_age) & ~head_or_spouse
        # Treat earnings reported for a person as paid directly to that person.
        gross_earned = person("tanf_gross_earned_income", period)
        return where(exempt, 0, gross_earned)
