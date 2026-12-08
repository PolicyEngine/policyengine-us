from policyengine_us.model_api import *


class medicaid_irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income used for Medicaid MAGI filing-threshold checks"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
    )

    def formula(person, period, parameters):
        dependent_sources = {
            "taxable_social_security": "dependent_taxable_social_security",
            "taxable_railroad_social_security_equivalent_benefits": (
                "dependent_taxable_railroad_social_security_equivalent_benefits"
            ),
        }
        dependent = person("is_tax_unit_dependent", period)
        total = 0
        for source in parameters(period).gov.irs.gross_income.sources:
            income = add(person, period, [source])
            if source in dependent_sources and dependent.any():
                income = where(
                    dependent, person(dependent_sources[source], period), income
                )
            total += max_(0, income)
        return total
