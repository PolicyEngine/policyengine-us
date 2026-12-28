from policyengine_us.model_api import *


class roth_catch_up_sponsor_wages(Variable):
    value_type = float
    entity = Person
    label = "Prior-year Social Security wages attributable to the employer plan sponsor"
    unit = USD
    definition_period = YEAR
    documentation = "Common sponsor wages for employer plans, or -1 if unknown."
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=23"
    )

    def formula(person, period, parameters):
        reported_wages = person("retirement_plan_sponsor_prior_year_fica_wages", period)
        use_payroll_wages = (reported_wages == -1) & person(
            "retirement_plan_sponsor_paid_all_prior_year_fica_wages", period
        )
        return where(
            use_payroll_wages,
            person("payroll_tax_gross_wages", period.last_year),
            reported_wages,
        )


def sponsor_requires_roth_catch_up(
    person, period, parameters, plan_wages, shared_wages
):
    wages = where(plan_wages == -1, shared_wages, plan_wages)
    threshold = parameters(
        period
    ).gov.irs.gross_income.retirement_contributions.catch_up.roth_catch_up_wage_threshold
    return (person("k401_catch_up_limit", period) > 0) & (wages > threshold)
