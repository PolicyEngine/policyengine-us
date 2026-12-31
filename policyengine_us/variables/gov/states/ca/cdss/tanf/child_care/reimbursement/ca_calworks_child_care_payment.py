from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    extra_hours,
    reports_no_care,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement._rate_ceiling import (
    rate_ceiling,
)


class ca_calworks_child_care_payment(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_child_care_eligible"
    reference = "https://www.law.cornell.edu/regulations/california/5-CCR-18075"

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
    hours = extra_hours(person, period, parameters)
    if hours.any():
        hourly = rate_ceiling(person, period, parameters, "PART_TIME_HOURLY")
        weekly = rate_ceiling(person, period, parameters, "FULL_TIME_WEEKLY")
        ceiling += min_(hours * hourly, weekly) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    return min_(ceiling, child_bill(person, period))


def child_bill(person, period):
    """The child's charge. Only children in care share a family's one bill."""
    name = "pre_subsidy_childcare_expenses"
    charge = person(name, period)
    if has_input_for_period(person.simulation, name, period.this_year):
        return charge
    no_care = reports_no_care(person, period)
    in_care = (charge > 0) & ~no_care
    freed = person.spm_unit.sum(charge * no_care)
    share = freed / max_(person.spm_unit.sum(in_care), 1)
    return (charge + share) * in_care
