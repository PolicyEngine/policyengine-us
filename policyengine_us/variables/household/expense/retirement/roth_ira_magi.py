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
    roth_ira_phased_limit,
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
        before_ss = roth_income_before_ss(tax_unit, period)
        filer_magi = before_ss + filer_taxable_social_security(
            person, period, parameters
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


def roth_income_before_ss(tax_unit, period):
    return (
        tax_unit("ira_219g_magi", period)
        - tax_unit("ira_219g_taxable_social_security", period)
        - tax_unit_non_dep_sum("taxable_roth_conversions", tax_unit, period)
    )


def filer_taxable_social_security(person, period, parameters):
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

    taxable_benefits = benefit_calculator(tax_unit, period, parameters, gross_ss)
    if _is_supplied(person.simulation, "traditional_ira_deduction", period):
        return taxable_benefits(
            tax_unit_non_dep_sum("traditional_ira_deduction", tax_unit, period)
        )

    allocation = IRAContributionAllocation(person, period, parameters)
    deductible_limit = person("ira_219g_deductible_limit", period)
    cap = person("roth_ira_joint_earner_cap", period)
    return taxable_benefits(allocation.traditional_deduction(cap, deductible_limit))


def benefit_calculator(tax_unit, period, parameters, gross_ss):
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

    return taxable_benefits


class roth_ira_joint_earner_cap(Variable):
    value_type = float
    entity = Person
    label = "Roth contribution ceiling from spousal IRA and Social Security feedback"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.irs.gov/pub/irs-pdf/p590a.pdf#page=41",
        "https://www.law.cornell.edu/uscode/text/26/219#c",
    )

    def formula_2026(person, period, parameters):
        allocation = IRAContributionAllocation(person, period, parameters)
        unrestricted = allocation.dollar_limit
        tax_unit = person.tax_unit
        gross_ss = tax_unit("tax_unit_social_security_for_taxability", period)
        earner = (
            allocation.joint
            & allocation.filer
            & (allocation.compensation > allocation.spouse_compensation)
            & (allocation.desired_roth > 0)
            & (gross_ss > 0)
        )
        if not np.any(earner) or any(
            _is_supplied(person.simulation, name, period)
            for name in (
                "roth_ira_magi",
                "traditional_ira_deduction",
                "taxable_social_security",
                "tax_unit_taxable_social_security",
                "tax_unit_combined_income_for_social_security_taxability",
                "taxable_ss_magi",
            )
        ):
            return unrestricted

        phase = allocation.phase_out
        end, width = roth_ira_phaseout_range(person, period, phase)
        before_ss = roth_income_before_ss(tax_unit, period)
        benefits = benefit_calculator(tax_unit, period, parameters, gross_ss)
        deductible = person("ira_219g_deductible_limit", period)

        # A larger Roth contribution leaves less compensation for the
        # spousal deduction, so taxable benefits rise and the cap falls.
        # Search Worksheet 2-2 steps for the largest feasible contribution.
        # The request itself can be smaller than the last rounded step.
        interval = phase.rounding_interval
        request = allocation.desired_roth * allocation.generated_scale(
            allocation.own_limit
        )
        low = np.zeros_like(request)
        high = where(earner, np.ceil(request / interval), 0)
        while np.any(low < high):
            step = (low + high + 1) // 2
            candidate = min_(request, step * interval)
            deduction = allocation.traditional_deduction(candidate, deductible)
            magi = before_ss + benefits(deduction)
            fraction = roth_ira_phaseout_fraction(magi, end, width)
            allowed = roth_ira_phased_limit(allocation.own_limit, fraction, phase)
            feasible = candidate <= allowed
            low = where(feasible, step, low)
            high = where(feasible, high, step - 1)
        return where(earner, low * interval, unrestricted)
