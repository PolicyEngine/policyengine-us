from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    with_magi_roles,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_tax_exempt_social_security import (
    dependent_magi_adjustments,
)


class medicaid_adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for Medicaid MAGI household rules"
    unit = USD
    documentation = (
        "Each MAGI filer, including an inferred filer, counts gross income "
        "less their share of above-the-line deductions, plus taxable basic "
        "income. Every other member uses their own return's AGI, "
        "including taxable Social Security and basic income and allowing "
        "their own losses and deductions. Taxable care benefits enter income "
        "and qualified Medicaid waiver pay stays out before figuring taxable "
        "Social Security. A loss can offset another household member's income."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e",
    )

    def formula(person, period, parameters):
        person = with_magi_roles(person, period)
        gross_income = person("medicaid_irs_gross_income", period)
        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += person("basic_income_person", period)

        adjustment, taxable = dependent_magi_adjustments(person, period, parameters)
        # Replace the taxable share already in the dependent's AGI.
        dependent_agi = (
            person("dependent_adjusted_gross_income", period)
            + adjustment
            + (taxable - person("dependent_taxable_social_security", period))
        )
        return where(person("is_aca_filer", period), agi, dependent_agi)
