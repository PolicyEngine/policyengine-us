from policyengine_us.model_api import *


class sd_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "South Dakota TANF countable earned income for person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/7076.pdf#page=1",
        "https://sdlegislature.gov/Rules/Administrative/67:10:03:05",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        gross_earned = person("tanf_gross_earned_income", period)
        p = parameters(period).gov.states.sd.dss.tanf.income.earned_income_disregard
        # Per ARSD 67:10:03:05: Each employed member receives
        # $90 flat deduction + 20% of remaining gross earned income
        after_flat = max_(gross_earned - p.flat_deduction, 0)
        return after_flat * (1 - p.percentage)

    def formula_2009_12_21(person, period, parameters):
        year = period.this_year
        is_student = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        is_dependent_child = person("is_child", year) & person(
            "is_tax_unit_dependent", year
        )
        countable_earned = sd_tanf_countable_earned_income_person.formula(
            person, period, parameters
        )
        return where(is_dependent_child & is_student, 0, countable_earned)
