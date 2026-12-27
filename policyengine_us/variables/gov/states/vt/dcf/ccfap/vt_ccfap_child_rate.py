from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    month_average,
    month_parts,
    qualifies_in_parts,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_state_rate import (
    weekly_state_rate,
)


def provider_rates(person, period, parameters):
    """What the state counts for the child's provider in each part of the month.

    From December 17, 2023 that is the state rate, whatever the provider charges.
    Before, it was the lesser of the state rate and the provider's rate, and the
    child's bill stands in for that. With no bill the charge is unknown, so nothing
    caps the state rate.
    """
    # Source: CCFAP Understanding Payments (Q3 and "Jane Smith" example)
    # https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf
    year = period.this_year
    bill = person("vt_ccfap_child_bill", period)
    # A separate after-school bill leaves the charge unknown when the regular
    # charge is 0.
    after_school = person("after_school_expenses", year) > 0
    charge_unknown = (bill == 0) & (
        ~reports_childcare_charge(person, year) | after_school
    )
    state_rate = person("vt_ccfap_state_rate", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    days = [day for day, _ in month_parts(period, parameters)]
    weekly_rates = [weekly_state_rate(person, period, parameters, day) for day in days]
    average = month_average(weekly_rates, period, parameters)
    rates = []
    for day, weekly_rate in zip(days, weekly_rates):
        p = parameters(day).gov.states.vt.dcf.ccfap.rates
        rate = state_rate * (weekly_rate / average)
        uncapped = p.pays_above_provider_charge | charge_unknown
        rates.append(where(uncapped, rate, min_(rate, max_(bill, 0))))
    return rates


def rates_in_parts(person, period, parameters):
    """The month's rate for the child in each part of the month.

    Each part has the rate table of its own days, and no rate if the family doesn't
    qualify on them.
    """
    month_rate = person("vt_ccfap_child_rate", period).astype(np.float64)
    qualifies = qualifies_in_parts(person.spm_unit, period, parameters)
    rates = provider_rates(person, period, parameters)
    average = month_average(rates, period, parameters)
    # Without a rate in either part, one that the household enters counts on every day.
    average_or_one = where(average > 0, average, 1)
    return [
        qualified * month_rate * where(average > 0, rate / average_or_one, 1)
        for qualified, rate in zip(qualifies, rates)
    ]


class vt_ccfap_child_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible_child"
    label = "Monthly Vermont CCFAP rate for the child before the family share"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf#page=1",
        # PDF page 13 covers actual attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        # PDF pages 1, 6 and 11 cover the effective date, coded days and
        # payment for weeks of submitted attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=1",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=11",
        "https://legislature.vermont.gov/statutes/section/33/035/03514",
    )

    def formula(person, period, parameters):
        # Section V pays from the first through the last week of submitted
        # attendance under the revision issued June 28, 2024 and effective
        # June 30, 2024. The 2009 rule uses the first and last days of actual
        # attendance. Use the care hours or days a household enters to estimate
        # attendance when a child young enough for the program has them, and
        # count a sibling without a schedule who has a positive charge of their
        # own. A schedule cannot capture payable coded days on an active
        # certificate. Use positive bill shares when no such child has one.
        bill = person("vt_ccfap_child_bill", period)
        in_care = person("vt_ccfap_has_care_schedule", period) | (bill > 0)
        rates = provider_rates(person, period, parameters)
        return month_average(rates, period, parameters) * in_care
