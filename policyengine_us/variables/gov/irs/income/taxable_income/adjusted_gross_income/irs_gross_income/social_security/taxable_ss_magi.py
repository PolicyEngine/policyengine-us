from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.tax_unit_taxable_section_86_benefits import (
    SECTION_86_GROSS_INCOME_SOURCES,
)


def taxable_ss_magi_before_floor(tax_unit, period, parameters):
    irs = parameters(period).gov.irs
    gross_income_sources = irs.gross_income.sources
    ss_magi = irs.social_security.taxability.income
    # Total UI stands in for taxable UI. Reforms which drop the UI
    # variable from gross income drop it from SS-related MAGI too.
    income_sources_without_ss = [
        (
            "total_unemployment_compensation"
            if income_source == "taxable_unemployment_compensation"
            else income_source
        )
        for income_source in gross_income_sources
        # IRC 86(b)(2)(A): determined without regard to section 86.
        if income_source not in SECTION_86_GROSS_INCOME_SOURCES
    ]
    income_sources_without_ss.append("tax_exempt_interest_income")
    gross_income = 0
    person = tax_unit.members
    not_dependent = ~person("is_tax_unit_dependent", period)
    for source in income_sources_without_ss:
        # Add positive values only - losses are deducted later.
        gross_income += not_dependent * max_(0, add(person, period, [source]))
    gross_income = tax_unit.sum(gross_income)
    # IRC 86(b)(2)(A): determined without regard to section 911. Income
    # inputs are net of the section 911 amounts; add them back in full
    # (Form 2555 lines 45 and 50).
    gross_income += tax_unit("section_911_excluded_income", period)
    above_the_line_deductions = irs.ald.deductions
    revoked_deductions = ss_magi.revoked_deductions
    deductions = [
        deduction
        for deduction in above_the_line_deductions
        if deduction not in revoked_deductions
    ]
    # A tax unit dependent's deductions are on their own return.
    total_deductions = tax_unit_non_dep_add(
        tax_unit,
        period,
        deductions,
        include_dependents=irs.ald.filer_amounts_recorded_on_dependents,
    )
    return gross_income - total_deductions


class taxable_ss_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Modified adjusted gross income (SS)"
    unit = USD
    documentation = "Income used to determine taxability of Social Security."
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/86"

    def formula(tax_unit, period, parameters):
        # Include deductible losses before adding half of the benefits.
        return taxable_ss_magi_before_floor(tax_unit, period, parameters)
