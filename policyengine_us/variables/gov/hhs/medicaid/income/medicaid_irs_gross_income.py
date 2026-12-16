from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)


class medicaid_irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income used for Medicaid MAGI filing-threshold checks"
    documentation = (
        "Gross income for the filing test under 42 CFR 435.603(d)(2). "
        "A dependent counts gains before losses and the Social Security "
        "taxable on their own return. Filers use the amounts in their AGI."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=2",
    )

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period)
        total = 0
        for source in parameters(period).gov.irs.gross_income.sources:
            amount = add(person, period, [source])
            if source == "capital_gains":
                amount = where(dependent, gross_capital_gains(person, period), amount)
            elif source == "taxable_social_security":
                taxable = person("dependent_taxable_social_security", period)
                amount = where(dependent, taxable, amount)
            total += max_(0, amount)
        return total
