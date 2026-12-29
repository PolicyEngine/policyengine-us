from policyengine_core.periods import period as to_period
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)


class ne_child_care_subsidy_authorized_weekly_hours(Variable):
    value_type = float
    entity = Person
    unit = "hour"
    definition_period = MONTH
    quantity_type = STOCK
    label = "Nebraska Child Care Subsidy authorized weekly care hours"
    defined_for = StateCode.NE
    documentation = (
        "Enter authorized hours separately from weekly attendance. For a "
        "combined provider week across siblings, enter the total once, counting "
        "overlap once. Without daily details use childcare_hours_per_week."
    )
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.activity
        hours, _ = attendance_hours(person, period.this_year, p)
        return hours


def input_rows(person, name, period, values):
    """Identify actual inputs when one entry bypasses a whole formula."""
    simulation = person.simulation
    supplied = has_input_for_period(simulation, name, period)
    if period.unit == MONTH:
        supplied |= has_input_for_period(simulation, name, period.this_year)
    if not supplied:
        return np.zeros(person.count, dtype=bool)
    entries = entered_values(person, name, period)
    if entries is None:
        return np.ones(person.count, dtype=bool)
    entered = np.array([value is not None for value in entries])
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", {}
    )
    # An axis sets the same person in each repetition, even at zero.
    for group in situation.get("axes") or ():
        for axis in group:
            if axis["name"] != name:
                continue
            when = to_period(axis.get("period") or period)
            if when == period or when == period.this_year:
                index = axis.get("index") or 0
                entered[index :: len(situation["people"])] = True
    # A runtime array can replace the original entries. With no row
    # evidence at all its zeros are indistinguishable from reported zeros.
    if not np.any(entered):
        return np.ones(person.count, dtype=bool)
    return entered | (values != 0)


def attendance_hours(person, year, activity):
    weekly = person("childcare_hours_per_week", year)
    entered = input_rows(person, "childcare_hours_per_week", year, weekly)
    daily = min_(person("childcare_hours_per_day", year), activity.max_daily_hours)
    scheduled = daily * person("childcare_days_per_week", year)
    hours = where(entered, weekly, scheduled)
    hours = where(scheduled > 0, min_(hours, scheduled), hours)
    return min_(hours, activity.max_weekly_hours), entered | (scheduled > 0)
