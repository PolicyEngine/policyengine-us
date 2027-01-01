from policyengine_core.holders.helpers import get_input_branch

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    is_afdc_fc,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ca_foster_care_minor_dependent(Variable):
    value_type = bool
    entity = Person
    label = "California foster care minor dependent"
    definition_period = MONTH
    defined_for = StateCode.CA

    def set_input(holder, period, array):
        # Normal annual dispatch keeps existing monthly inputs, including
        # false placeholders created for parents with no entry.
        if period.unit == YEAR and getattr(holder.simulation, "_ltss_init_done", False):
            branch = get_input_branch(holder)
            for month in period.get_subperiods(MONTH):
                entered = reported(holder.population, holder.variable.name, month)
                if entered.any() and not entered.all():
                    holder.set_input(month, array, branch_name=branch)
        set_input_dispatch_by_period(holder, period, array)

    def formula(person, period, parameters):
        return dependent_by_placement(person, period, parameters)


def each_age_in_month(person, period):
    """Keep entered monthly ages, including zero, and fill missing rows."""
    age = person("age_in_month", period)
    entered = reported(person, "age_in_month", period)
    if not entered.any() or entered.all():
        return age
    return where(entered, age, person("age", period.this_year))


def dependent_by_placement(person, period, parameters):
    age = each_age_in_month(person, period)
    p = parameters(period).gov.states.ca.foster_care
    age_eligible = age < p.age_threshold
    placement = effective_placement(person, period, parameters, infant=False)
    arc = placement == placement.possible_values.APPROVED_RELATIVE_CAREGIVER
    return age_eligible & (is_afdc_fc(placement) | arc)


def dependent_status(person, period, parameters):
    """Keep each entered status and work out the missing ones.

    Once anybody's status is entered, Core stores false for everybody else.
    """
    name = "ca_foster_care_minor_dependent"
    status = person(name, period)
    # A later array supplies every row for the month or the whole year.
    later = getattr(person.simulation.get_holder(name), "_ltss_set_inputs", None) or ()
    if any(set_period.contains(period) for _, set_period in later):
        return status
    entered = reported(person, name, period)
    # Nothing entered, or an array that does not record who entered it.
    if entered.all() or not entered.any():
        return status
    return where(entered, status, dependent_by_placement(person, period, parameters))
