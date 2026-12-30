from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    person_schedule_d_gains,
)


class irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income"
    unit = USD
    documentation = "Gross income, as defined in the Internal Revenue Code."
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s61/",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
    )

    def formula(person, period, parameters):
        return on_federal_return(person, period) * own_gross_income(
            person, period, parameters
        )


def own_gross_income(person, period, parameters):
    """Gross income before deciding whose return reports it."""
    sources = parameters(period).gov.irs.gross_income.sources
    # Add in 64 bits. Each addition in 32 bits can round by a fraction of a
    # cent, and gross income is compared with filing levels to the cent.
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        # Add positive values only - losses are deducted later.
        amount = (
            person_schedule_d_gains(person, period)
            if source == "capital_gains"
            else add(person, period, [source])
        )
        total += max_(0, amount)
    # Live-in Medicaid waiver pay stays in employment income but is
    # excluded as difficulty of care payments (IRS Notice 2014-7, IRC
    # 131; Schedule 1 line 8s).
    excluded = person("excluded_medicaid_waiver_payments", period)
    return total - excluded


def unrelated_gross_income(person, period, parameters):
    """Income omitted from the return that still counts for the household."""
    unrelated = unrelated_nonfiler(person, period)
    if not unrelated.any():
        return np.zeros(person.count, dtype=np.float32)
    return unrelated * own_gross_income(person, period, parameters).astype(np.float32)


def individual_gross_income(person, period, parameters):
    """Keep reported gross income except for unrelated nonfilers."""
    stored = person("irs_gross_income", period)
    unrelated = unrelated_nonfiler(person, period)
    if not unrelated.any():
        return stored
    return where(
        unrelated,
        own_gross_income(person, period, parameters).astype(stored.dtype),
        stored,
    )
