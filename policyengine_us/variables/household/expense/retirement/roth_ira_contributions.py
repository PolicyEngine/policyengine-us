from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)


class roth_ira_contributions(Variable):
    value_type = float
    entity = Person
    label = "Roth IRA contributions"
    unit = USD
    documentation = (
        "Roth IRA contributions after applying the combined traditional "
        "and Roth IRA contribution limit. If desired IRA contributions exceed "
        "the limit, PolicyEngine scales them proportionally. From 2026, the "
        "Roth IRA modified adjusted gross income limit caps the resulting Roth "
        "amount."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/chapter-I/subchapter-A/part-1/section-1.408A-3",
        # PDF pages 4-5.
        "https://www.irs.gov/pub/irs-drop/n-25-67.pdf#page=4",
        # PDF pages 40-43.
        "https://www.irs.gov/pub/irs-pdf/p590a.pdf#page=40",
    )

    def formula(person, period, parameters):
        desired = person("roth_ira_contributions_desired", period)
        scale = person("ira_contribution_scale", period)
        return desired * scale

    def formula_2026(person, period, parameters):
        contribution = roth_ira_contributions.formula(person, period, parameters)
        p = parameters(period).gov.irs.gross_income.retirement_contributions
        phase_out = p.roth_ira.phase_out
        tax_unit = person.tax_unit
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        living_apart = separate & ~tax_unit("cohabitating_spouses", period)

        dependent = person("is_tax_unit_dependent", period)
        dependent_lives_with_spouse = dependent & person(
            "dependent_lives_with_spouse", period
        )
        single_schedule = (living_apart | dependent) & ~dependent_lives_with_spouse
        start = select(
            [single_schedule, dependent_lives_with_spouse],
            [phase_out.start.SINGLE, phase_out.start.SEPARATE],
            default=phase_out.start[filing_status],
        )
        width = select(
            [single_schedule, dependent_lives_with_spouse],
            [phase_out.width.SINGLE, phase_out.width.SEPARATE],
            default=phase_out.width[filing_status],
        )
        # Roth IRA MAGI uses section 219(g) MAGI with Roth conversions excluded.
        filer_magi = tax_unit("ira_219g_magi", period) - tax_unit_non_dep_sum(
            "taxable_roth_conversions", tax_unit, period
        )
        income, deductions = dependent_income_and_deductions(person, period, parameters)
        before_ira_and_ss = income - add(
            person,
            period,
            [d for d in deductions if d != "dependent_traditional_ira_deduction"],
        )
        dependent_ss = dependent_taxable_social_security_amount(
            person,
            period,
            parameters,
            before_ira_and_ss + person("tax_exempt_interest_income", period),
        )
        dependent_magi = (
            before_ira_and_ss
            + dependent_ss
            - person("taxable_roth_conversions", period)
        )
        magi = where(dependent, dependent_magi, filer_magi).astype(np.float64)

        end = start + width
        limit = person("ira_contribution_limit", period)
        remaining_income = clip(end - magi, 0, width)
        interval = phase_out.rounding_interval
        rounded_limit = (
            np.ceil(limit * remaining_income / (width * interval)) * interval
        )
        roth_limit = where(magi >= end, 0, max_(phase_out.minimum, rounded_limit))
        return min_(contribution, roth_limit)
