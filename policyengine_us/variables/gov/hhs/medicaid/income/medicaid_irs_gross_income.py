from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_tax_exempt_social_security import (
    dependent_magi_adjustments,
)


class medicaid_irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income used for Medicaid MAGI filing-threshold checks"
    documentation = (
        "Gross income for the filing test under 42 CFR 435.603(d)(2). "
        "Wages exclude qualified Medicaid waiver payments and include taxable "
        "dependent care benefits. A dependent counts gains before losses and the Social Security "
        "taxable on their own return. Filers use the amounts in their AGI."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=2",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf#page=5",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        total = 0
        for source in parameters(period).gov.irs.gross_income.sources:
            amount = add(person, period, [source])
            if source == "irs_employment_income":
                amount = amount - person("excluded_medicaid_waiver_payments", period)
            elif source == "capital_gains":
                amount = where(dependent, gross_capital_gains(person, period), amount)
            elif source == "taxable_social_security":
                _, taxable = dependent_magi_adjustments(person, period, parameters)
                amount = where(dependent, taxable, amount)
            total += max_(0, amount)
        return total
