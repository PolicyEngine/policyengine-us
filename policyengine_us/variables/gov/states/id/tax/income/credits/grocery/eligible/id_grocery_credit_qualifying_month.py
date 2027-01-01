from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


def barred_from_snap_by_status(person, period, parameters):
    """Apply each SNAP status or waiting period entry only to its owner."""
    status_entry = "is_snap_immigration_status_eligible"
    waiting_entry = "meets_snap_qualified_alien_waiting_period"
    simulation = person.simulation
    status_entered = has_input_for_period(simulation, status_entry, period)
    waiting_entered = has_input_for_period(simulation, waiting_entry, period)
    if not (status_entered or waiting_entered):
        return ~person(status_entry, period)

    # Core fills missing entries with false. Recover the calculated answer
    # for each person without an entry, starting with the five-year wait.
    snap = parameters(period).gov.usda.snap.eligibility
    year = period.this_year
    status = person("immigration_status", year).decode_to_str()
    waited = person(waiting_entry, period)
    if waiting_entered:
        subject = np.isin(status, snap.waiting_period.subject_immigration_statuses)
        completed = person("years_since_us_entry", year) >= snap.waiting_period.years
        exempt = person("is_snap_alien_waiting_period_exempt", period)
        entered = entered_by_person(person, waiting_entry, period)
        waited = where(entered, waited, ~subject | completed | exempt)
    eligible = np.isin(status, snap.eligible_immigration_statuses) & waited
    if status_entered:
        entered = entered_by_person(person, status_entry, period)
        eligible = where(entered, person(status_entry, period), eligible)
    return ~eligible


class id_grocery_credit_qualifying_month(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for the Idaho grocery credit in the given month"
    definition_period = MONTH
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3024A/",
        "https://adminrules.idaho.gov/rules/current/35/350101.pdf#page=107",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=13",
    )

    def formula(person, period, parameters):
        snap_received = person.spm_unit("receives_snap", period)
        # Computing SNAP itself needs status parameters unavailable before 2015.
        # In those years count only reported receipt or an entered allotment.
        if period.start.year >= 2015 or has_input_for_period(
            person.simulation, "snap", period
        ):
            snap_received = snap_received | (person.spm_unit("snap", period) > 0)
        if period.start.year < 2015:
            return ~person("is_incarcerated", period) & ~snap_received
        # Rule 771.03 asks whether the individual received SNAP.
        outside_snap = person(
            "is_snap_ineligible_student", period
        ) | barred_from_snap_by_status(person, period, parameters)
        # An entry says whether the person was left out of the SNAP household.
        entry = "is_snap_excluded_member"
        entered = np.zeros(person.count, dtype=bool)
        if has_input_for_period(person.simulation, entry, period):
            entered = entered_by_person(person, entry, period)
            outside_snap = where(entered, person(entry, period), outside_snap)
        # If nobody remains, assign reported SNAP only to people without an entry.
        outside_snap = outside_snap & (entered | person.spm_unit.any(~outside_snap))
        p = parameters(period).gov.states.id.tax.income.credits.grocery
        status = person("immigration_status", period.this_year)
        undocumented = status == status.possible_values.UNDOCUMENTED
        # Incarcerated people are not eligible for the grocery credit
        return (
            ~person("is_incarcerated", period)
            & ~(snap_received & ~outside_snap)
            & ~(undocumented & p.undocumented_excluded)
        )
