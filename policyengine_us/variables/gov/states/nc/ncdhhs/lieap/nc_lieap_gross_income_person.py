from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values, reported
from policyengine_us.variables.gov.states.nc.ncdhhs.lieap.nc_lieap_income import (
    december_access,
)


def countable_ssi(person, period, p):
    # EP-300.09 A uses prior-month income. Keep the annual approximation
    # unless this person supplied monthly SSI for the application year.
    annual = add(person, period, ["ssi"])
    months = period.get_subperiods(MONTH)
    entries = [reported(person, "ssi", month) for month in months]
    monthly = np.logical_or.reduce(entries)
    yearly = entered_values(person, "ssi", period)
    if yearly is not None:
        monthly &= np.array([value is None for value in yearly])
    if not np.any(monthly):
        return annual
    # EP-300.02 A allows January through March and, for some households,
    # the preceding December. Never impute a prior-year payment.
    seasonal = np.zeros(person.count)
    steady = monthly.copy()
    january = np.zeros(person.count)
    for month, entered in zip(months[:3], entries[:3]):
        if month != months[2]:
            steady &= entered
        if np.any(entered):
            payment = person("ssi", month)
            seasonal += where(entered, payment, 0)
            if month == months[0]:
                january = payment.astype(np.float64)
            elif month == months[1]:
                steady &= payment == january
            else:
                # SSI that ended in March may count as nothing for a March
                # applicant, so keep the annual average.
                steady &= ~entered | (payment > 0) | (january <= 0)
    december = period.first_month.offset(-1, "month")
    entered = reported(person, "ssi", december) & monthly
    if np.any(entered):
        unit = person.spm_unit.reference_entity
        eligible = unit.project(december_access(unit, period, p))
        if np.any(entered & eligible):
            payment = person("ssi", december)
            seasonal += where(entered & eligible, payment, 0)
            steady &= ~(entered & eligible) | (payment == january)
    # EP-300.09 uses the month before the application month. Equal January
    # and February payments count as a full month. Without an application
    # month, changing payments keep the year's average, and a season without
    # any payment counts as zero.
    seasonal = where(steady, january * MONTHS_IN_YEAR, where(seasonal > 0, annual, 0))
    return where(monthly, seasonal, annual)


class nc_lieap_gross_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "North Carolina LIEAP gross income per person"
    defined_for = StateCode.NC
    reference = (
        # Section 300.09 (pages 10-13) and Section 300.10 (pages 15-17).
        "https://policies.ncdhhs.gov/wp-content/uploads/EP-300-5.1.2026.pdf#page=10",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.lieap
        # Section 300.09 A takes the types of income to count from the FNS
        # manual, not its base periods or net-income deductions. The unearned
        # sources are listed for LIEAP itself, so a change to the federal SNAP
        # list does not change LIEAP income. Rental income, which LIEAP counts
        # as earned income, is in nc_lieap_earned_income only.
        unearned = max_(
            add(person, period, p.unearned_income_sources)
            + countable_ssi(person, period, p),
            0,
        )
        return person("nc_lieap_earned_income", period) + unearned
