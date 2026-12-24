from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
    taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.taxable_ss_magi import (
    taxable_ss_magi_amount,
)
from policyengine_us.variables.household.expense.retirement._ira_contribution_allocation import (
    IRAContributionAllocation,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    _is_supplied,
)
from policyengine_us.variables.household.expense.retirement._roth_ira_phaseout import (
    roth_ira_phaseout_fraction,
    roth_ira_phaseout_range,
)


class roth_ira_magi(Variable):
    value_type = float
    entity = Person
    label = "Modified adjusted gross income for Roth IRA contributions"
    unit = USD
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-pdf/p590a.pdf#page=41"

    def formula_2026(person, period, parameters):
        tax_unit = person.tax_unit
        # The 219(g) base already reverses the worksheet's deductions and
        # exclusions. Replace its pre-deduction Social Security with the
        # taxable amount from the return, and subtract Roth conversions.
        before_ss = (
            tax_unit("ira_219g_magi", period)
            - tax_unit("ira_219g_taxable_social_security", period)
            - tax_unit_non_dep_sum("taxable_roth_conversions", tax_unit, period)
        )
        filer_magi = before_ss + filer_taxable_social_security(
            person, period, parameters, before_ss
        )

        dependent = person("is_tax_unit_dependent", period)
        if not np.any(dependent):
            return filer_magi
        income, deductions = dependent_income_and_deductions(person, period, parameters)
        # Line 1e is part of the dependent's own income for this worksheet.
        income += max_(0, person("taxable_dependent_care_benefits", period))
        before_ira_and_ss = income - add(
            person,
            period,
            [d for d in deductions if d != "dependent_traditional_ira_deduction"],
        )
        dependent_ss = dependent_taxable_social_security_amount(
            person,
            period,
            parameters,
            before_ira_and_ss
            - person("dependent_traditional_ira_deduction", period)
            + person("tax_exempt_interest_income", period),
        )
        dependent_magi = (
            before_ira_and_ss
            + dependent_ss
            - person("taxable_roth_conversions", period)
        )
        return where(dependent, dependent_magi, filer_magi)


def filer_taxable_social_security(person, period, parameters, roth_magi_before_ss):
    tax_unit = person.tax_unit
    if _is_supplied(person.simulation, "taxable_social_security", period):
        return tax_unit_non_dep_sum("taxable_social_security", tax_unit, period)
    # These inputs break the dependency on the traditional IRA deduction,
    # so the ordinary return can supply the benefits directly.
    if any(
        _is_supplied(person.simulation, name, period)
        for name in (
            "tax_unit_taxable_social_security",
            "tax_unit_combined_income_for_social_security_taxability",
            "taxable_ss_magi",
        )
    ):
        return tax_unit("tax_unit_taxable_social_security", period)

    gross_ss = tax_unit("tax_unit_social_security_for_taxability", period)
    if not np.any(gross_ss):
        return gross_ss

    p = parameters(period).gov.irs
    rates = p.social_security.taxability
    filing_status = tax_unit("filing_status", period)
    cohabiting_separate = (
        filing_status == filing_status.possible_values.SEPARATE
    ) & tax_unit("filer_lives_with_spouse", period)
    base = where(
        cohabiting_separate,
        rates.threshold.base.separate_cohabitating,
        rates.threshold.base.main[filing_status],
    )
    adjusted_base = where(
        cohabiting_separate,
        rates.threshold.adjusted_base.separate_cohabitating,
        rates.threshold.adjusted_base.main[filing_status],
    )
    before_ira = taxable_ss_magi_amount(
        tax_unit, period, parameters, include_ira_deduction=False
    ).astype(np.float64)

    def taxable_benefits(deduction):
        combined = (
            before_ira - deduction + (rates.combined_income_ss_fraction * gross_ss)
        )
        return taxable_social_security_amount(
            gross_ss, combined, base, adjusted_base, rates
        )

    if _is_supplied(person.simulation, "traditional_ira_deduction", period):
        return taxable_benefits(
            tax_unit_non_dep_sum("traditional_ira_deduction", tax_unit, period)
        )

    allocation = IRAContributionAllocation(person, period, parameters)
    deductible_limit = person("ira_219g_deductible_limit", period)
    # A joint return may get a larger spousal traditional deduction as the
    # earner's allowed Roth contribution falls. Bracket the deduction by
    # allowing the full Roth contribution or none.
    low = allocation.traditional_deduction(1, deductible_limit)
    high = allocation.traditional_deduction(0, deductible_limit)
    if not np.any(taxable_benefits(low) != taxable_benefits(high)):
        return taxable_benefits(low)

    end, width = roth_ira_phaseout_range(person, period, allocation.phase_out)
    # Taxable benefits fall as the deduction rises. The Roth cap then rises
    # and leaves less compensation for the spousal deduction. Bisect to
    # resolve that feedback while keeping the Roth cap on the feasible side
    # of the rounded limit.
    low = low.astype(np.float64)
    high = high.astype(np.float64)
    while np.any(high - low > 0.0001):
        midpoint = (low + high) / 2
        fraction = roth_ira_phaseout_fraction(
            roth_magi_before_ss + taxable_benefits(midpoint), end, width
        )
        deduction = allocation.traditional_deduction(fraction, deductible_limit)
        low = where(midpoint <= deduction, midpoint, low)
        high = where(midpoint > deduction, midpoint, high)
    return taxable_benefits(low)
