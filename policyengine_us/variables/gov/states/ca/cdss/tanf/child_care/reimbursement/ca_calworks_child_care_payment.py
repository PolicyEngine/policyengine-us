from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
    care_schedule,
    entered_time_category,
    extra_hours,
    only_weekly_hours,
    reports_no_care,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement._rate_ceiling import (
    rate_ceiling,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement.ca_calworks_child_care_payment_factor import (
    adjustment_factor,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    shares_family_bill,
)


class ca_calworks_child_care_payment(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_child_care_eligible"
    reference = (
        "https://www.law.cornell.edu/regulations/california/5-CCR-18075",
        "https://codes.findlaw.com/ca/welfare-and-institutions-code/wic-sect-10374-5/",
    )

    def formula(person, period, parameters):
        return regional_market_rate_payment(person, period, parameters)


def regional_market_rate_payment(person, period, parameters):
    """The lower of the child's bill and the state's ceiling for the month."""
    payment_standard = person("ca_calworks_child_care_payment_standard", period)
    # Scale up hourly/daily/weekly values to month.
    time_coefficient = person("ca_calworks_child_care_time_coefficient", period)
    # Payment factor is a multiplier for disability, weekend service, etc.
    payment_factor = person("ca_calworks_child_care_payment_factor", period)
    ceiling = payment_standard * time_coefficient * payment_factor
    # 5 CCR 18075(a)(3): care beyond 52.5 hours a week is paid by the hour if
    # the provider's full-time rate leaves it out, up to another full-time rate.
    # A child whom the program doesn't cover has no ceiling to add to.
    hours = extra_hours(person, period, parameters) * (payment_standard > 0)
    if hours.any():
        hourly = rate_ceiling(person, period, parameters, "PART_TIME_HOURLY")
        weekly = rate_ceiling(person, period, parameters, "FULL_TIME_WEEKLY")
        # Of the adjustments, only those for special needs cover hourly rates.
        adjustment = adjustment_factor(person, period, parameters, "HOURLY")
        extra = min_(hours * hourly, weekly) * adjustment
        ceiling += extra * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    # WIC 10374.5(k)(1)(B): a month of daily payments stays within the full-time
    # monthly ceiling. (k)(2) sets no such limit on care paid by the week. Days
    # that don't belong to a known schedule are paid as entered.
    daily = billed_time_category(person, period, parameters) == "DAILY"
    daily &= ~care_schedule(person, period, parameters).mixed_years
    if daily.any():
        monthly = rate_ceiling(person, period, parameters, "FULL_TIME_MONTHLY")
        ceiling = where(daily, min_(ceiling, monthly * payment_factor), ceiling)
    ceiling = min_(ceiling, lowest_ceiling(person, period, parameters))
    return min_(ceiling, child_bill(person, period))


def lowest_ceiling(person, period, parameters):
    """The least a month that hourly or daily care can get for its hours a week.

    With only the hours a week entered, the length of a day is unknown, and the
    rules don't say what to pay. They can be short days at the hourly rate, or the
    fewest long days at the daily rate, each with its own adjustment. The model
    assumes the lower of the two. Other children have no such limit.
    """
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    schedule = care_schedule(person, period, parameters)
    entered = entered_time_category(person, period)
    by_hour_or_day = ["HOURLY", "DAILY"]
    applies = (
        only_weekly_hours(schedule)
        & np.isin(entered, by_hour_or_day)
        & np.isin(billed_time_category(person, period, parameters), by_hour_or_day)
    )
    if not applies.any():
        return np.full(person.count, np.inf)
    hours = schedule.hours_per_week

    def adjusted(rate_category, time_category):
        return rate_ceiling(
            person, period, parameters, rate_category
        ) * adjustment_factor(person, period, parameters, time_category)

    weekly = hours * adjusted("PART_TIME_HOURLY", "HOURLY")
    long_days = np.ceil(hours / 24) * adjusted("FULL_TIME_DAILY", "DAILY")
    one_long_day = hours >= p.daily_care.daily_child_care_hours_limit
    weekly = where(one_long_day, min_(weekly, long_days), weekly)
    return where(applies, weekly * WEEKS_IN_YEAR / MONTHS_IN_YEAR, np.inf)


def child_bill(person, period):
    """The child's own charge, or a share of what is left of the family's bill.

    Once anyone in the simulation enters a charge, Core stops splitting every
    family's bill. Split it here, among the children in care without a charge.
    An answer to shares_childcare_bill in another family doesn't count here.
    """
    year = period.this_year
    charge = person("pre_subsidy_childcare_expenses", year)
    entered = reports_childcare_charge(person, year)
    shares_bill = shares_family_bill(person, year)
    family_bill = person.spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    # A parent's entry is the family's bill, not one child's charge.
    children_charges = person.spm_unit.sum(charge * (entered & shares_bill))
    open_bill = max_(family_bill - children_charges, 0)
    in_care = shares_bill & ~entered & ~reports_no_care(person, period)
    share = open_bill * in_care / max_(person.spm_unit.sum(in_care), 1)
    return where(entered, charge, share) / MONTHS_IN_YEAR
