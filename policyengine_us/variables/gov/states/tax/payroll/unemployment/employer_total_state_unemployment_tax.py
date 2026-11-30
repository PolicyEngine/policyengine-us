from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.payroll.unemployment._jurisdictions import (
    quarterly_state_unemployment_tax_rates,
    taxable_wage_weighted_unemployment_tax_rate,
)


class employer_total_state_unemployment_tax(Variable):
    value_type = float
    entity = Person
    label = "Employer total state unemployment tax"
    documentation = (
        "Employer-level state unemployment tax liability from aggregate taxable "
        "earnings. Aggregate gross wages, when supplied, are spread evenly across "
        "quarters using a common wage profile. With only aggregate taxable wages, "
        "the model uses the worker's profile if taxable wages match or spreads "
        "taxable wages evenly across quarters."
    )
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        rate = person("employer_state_unemployment_tax_rate", period)
        taxable_earnings = person(
            "employer_total_taxable_earnings_for_state_unemployment_tax", period
        )
        gross_wages = person("employer_total_payroll_tax_gross_wages", period)
        override = person("employer_state_unemployment_tax_rate_override", period)
        use_aggregate_profile = (taxable_earnings > 0) & (override < 0)
        if use_aggregate_profile.any():
            rates = quarterly_state_unemployment_tax_rates(person, period, parameters)
            changes_within_year = (rates != rates[0]).any(axis=0)
            if (use_aggregate_profile & changes_within_year).any():
                worker_taxable = person(
                    "taxable_earnings_for_state_unemployment_tax", period
                )
                use_aggregate_profile &= changes_within_year & (
                    (gross_wages > 0) | (taxable_earnings != worker_taxable)
                )
                aggregate_rate = taxable_wage_weighted_unemployment_tax_rate(
                    rates, gross_wages, taxable_earnings
                )
                rate = where(use_aggregate_profile, aggregate_rate, rate)
        return rate * taxable_earnings
