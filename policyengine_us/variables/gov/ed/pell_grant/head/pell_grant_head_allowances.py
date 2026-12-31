from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    separate_returns,
    worksheet_step,
)


class pell_grant_head_allowances(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head allowances"
    documentation = (
        "Allowances against the total income of a dependent student's "
        "parents, or of an independent student and spouse, under the Student "
        "Aid Index formula (line 8 of Formulas A, B and C): income tax paid, "
        "the payroll tax allowance, the income protection allowance and the "
        "employment expense allowance. Before the Student Aid Index applies, "
        "it is an input."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#c",
        "https://uscode.house.gov/us/usc/t20/s1087pp/#b",
        "https://uscode.house.gov/us/usc/t20/s1087qq/#b",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(person, period, parameters):
        if not parameters(period).gov.ed.pell_grant.uses_sai:
            return 0
        # A tax that was entered can have cents. The worksheet's line has none.
        name = "pell_grant_head_income_tax_paid"
        tax = separate_returns(
            person.tax_unit.reference_entity,
            period,
            [name],
            lambda unit: unit(name, period),
        )
        income_tax = worksheet_step(
            person, period, person.tax_unit.transform_and_bubble_up(tax)
        )
        payroll_tax = person.tax_unit("pell_grant_head_payroll_tax_allowance", period)
        ipa = person("pell_grant_head_income_protection_allowance", period)
        employment_expense = person(
            "pell_grant_head_employment_expense_allowance", period
        )
        return income_tax + payroll_tax + ipa + employment_expense
