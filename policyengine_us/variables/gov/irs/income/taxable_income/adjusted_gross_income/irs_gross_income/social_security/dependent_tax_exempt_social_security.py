from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)


def dependent_magi_taxable_social_security(person, period, parameters):
    """Benefits included in the dependent's Medicaid gross income."""
    sources = parameters(period).gov.irs.gross_income.sources
    if "taxable_social_security" not in sources:
        return person.filled_array(0.0)

    # The qualifying-relative calculation cannot read taxable care benefits
    # because their exclusion depends on filing status. For Form 8962 we
    # can include line 1e and exclude Schedule 1 line 8s before applying
    # Pub. 915 Worksheet 1 to the dependent's own income.
    adjustment = person.filled_array(0.0)
    if "taxable_dependent_care_benefits" in sources:
        adjustment += person("taxable_dependent_care_benefits", period)
    if "irs_employment_income" in sources:
        adjustment -= person("excluded_medicaid_waiver_payments", period)
    taxable = person("dependent_taxable_social_security", period)
    if adjustment.any():
        modified_agi = person("dependent_taxable_ss_magi", period) + adjustment
        revised = dependent_taxable_social_security_amount(
            person, period, parameters, modified_agi
        )
        taxable = where(adjustment != 0, revised, taxable)
    return taxable


class dependent_tax_exempt_social_security(Variable):
    value_type = float
    entity = Person
    label = "Dependent's tax-exempt Social Security"
    unit = USD
    documentation = (
        "The dependent's Social Security benefits left out of their own "
        "AGI after including taxable care benefits and excluding qualified "
        "Medicaid waiver payments when figuring the taxable portion. "
        "Form 8962 Worksheet 1-2 adds this amount back for dependents who "
        "must file. Net repayments add zero."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        "https://www.irs.gov/pub/irs-prior/f1040--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=16",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=92",
    )

    def formula(person, period, parameters):
        benefits = person("social_security", period)
        taxable = dependent_magi_taxable_social_security(person, period, parameters)
        return max_(0, benefits - taxable)
