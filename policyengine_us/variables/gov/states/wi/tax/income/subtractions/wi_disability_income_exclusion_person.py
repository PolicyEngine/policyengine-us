from policyengine_us.model_api import *


class wi_disability_income_exclusion_person(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin disability income exclusion for each person"
    unit = USD
    documentation = (
        "wi_disability_income_exclusion allocated to each spouse by the "
        "disability pay each can exclude (Schedule 2440W lines 1-4)."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    # PDF pages 1-3
    reference = "https://www.revenue.wi.gov/TaxForms2024/2024-Schedule2440Wf.pdf#page=1"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.subtractions.disability_income
        eligible = person("is_tax_unit_head_or_spouse", period) & (
            person("age", period) < p.age_limit
        )
        disability_pay = person("permanent_disability_retirement_pay", period)
        excludable = eligible * min_(disability_pay, p.cap)
        total_excludable = person.tax_unit.sum(excludable)
        share = np.divide(
            excludable,
            total_excludable,
            out=np.zeros_like(excludable, dtype=float),
            where=total_excludable > 0,
        )
        return person.tax_unit("wi_disability_income_exclusion", period) * share
