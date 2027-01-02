from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import claim_start_dates
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_dates,
)


def open_claim_payments(person, period):
    days = person("unemployment_insurance_benefit_year_start_day", period)
    paid = person("unemployment_insurance_benefits_already_paid", period)
    return where(days < 0, paid, -1)


def read_for_known_balance(person, period, parameters, earliest, read):
    # A missing payment history retains the annual estimate. An explicit
    # zero identifies an open claim with its entire balance remaining.
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if not days.size:
        return read(parameters(period))
    dated = where(open_claim_payments(person, period) >= 0, days, max_(days, 0))
    dates = claim_start_dates(dated, period)
    dates = np.where(dated < 0, np.maximum(dates, np.datetime64(earliest)), dates)
    return read_at_dates(dates, parameters, read)


class unemployment_insurance_benefits_already_paid(Variable):
    value_type = float
    entity = Person
    label = "Unemployment insurance benefits already paid in an open benefit year"
    documentation = (
        "Regular state unemployment insurance benefits, with any dependents' "
        "allowance, for the weeks of the open benefit year that ended before the "
        "modeled period. The open benefit year is the one that began before the "
        "period: unemployment_insurance_benefit_year_start_day gives its start as "
        "a negative day. Count benefits for a week that ended before the period "
        "even if the state paid them later. Leave out the benefits of an earlier "
        "benefit year. Enter zero if no week was paid. The default, -1, means "
        "that no amount is entered. The amount counts only with a negative start "
        "day. Without one, an amount above zero still shows that the claim is "
        "not new, so a repeat claim with no earlier weekly amount gets nothing "
        "until its start day is entered. In weeks_unemployed, count only weeks that end within 52 weeks "
        "of the start day; later weeks belong to a new claim. A value set for one "
        "year does not carry over to later years. A direct input that "
        "PolicyEngine cannot derive from annual data. Alaska uses it for "
        "first and repeat claims (see ak_ui). New Jersey, South Dakota and Utah use "
        "it for a claim that began in the previous year (see nj_ui, sd_ui and ut_ui)."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    # A running total since a past date, not one year's flow.
    # default_uprating.py keeps it from growing with incomes in later years.
    quantity_type = STOCK

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook. The amount
        # paid by one January 1 is not the amount paid by the next.
        return simulation.calculate(variable_name, period)
