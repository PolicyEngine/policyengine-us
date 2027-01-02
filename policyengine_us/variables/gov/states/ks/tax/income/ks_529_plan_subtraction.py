from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.tax.income.deductions.pa_529_plan_deduction import (
    use_individual_contributions,
)


class ks_529_plan_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas subtraction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0117.html",
        "https://www.kansasstatetreasurer.ks.gov/learn_quest.html",
        "https://www.ksrevenue.gov/faqs-taxii.html",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.agi.subtractions.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        beneficiaries = add(
            tax_unit,
            period,
            ["count_529_contribution_beneficiaries"],
        )
        if period.start.year >= 2021:
            # A blank count implies one beneficiary for the filers' payments.
            # Exclude contributions made by dependents in that case.
            members = tax_unit.members
            payments = members("investment_in_529_plan_indv", period)
            dependent = members("is_tax_unit_dependent", period)
            left_out = dependent & ~tax_unit.project(beneficiaries > 0)
            contributions = where(
                use_individual_contributions(tax_unit, period),
                tax_unit.sum(payments * ~left_out),
                max_(contributions - tax_unit.sum(payments * left_out), 0),
            )
            beneficiaries = max_(beneficiaries, 1)
        cap = p.cap[filing_status] * beneficiaries
        return min_(contributions, cap)
