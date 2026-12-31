from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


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
        snap_received = (person.spm_unit("snap", period) > 0) | person.spm_unit(
            "receives_snap", period
        )
        # Rule 771.03 asks whether the individual received SNAP. The model
        # leaves these members out of the SNAP household.
        status_entry = "is_snap_immigration_status_eligible"
        barred_by_status = ~person(status_entry, period)
        if has_input_for_period(person.simulation, status_entry, period):
            # Core stores false for everybody who has no entry of their own.
            # Their status and waiting period decide, as in that variable.
            snap = parameters(period).gov.usda.snap.eligibility
            immigration = person("immigration_status", period.this_year)
            listed = np.isin(
                immigration.decode_to_str(), snap.eligible_immigration_statuses
            )
            waited = person("meets_snap_qualified_alien_waiting_period", period)
            entered = entered_by_person(person, status_entry, period)
            barred_by_status = where(entered, barred_by_status, ~(listed & waited))
        outside_snap = person("is_snap_ineligible_student", period) | barred_by_status
        # If that leaves nobody, the reported SNAP must be their own.
        outside_snap &= person.spm_unit.any(~outside_snap)
        # An entry says whether the person was left out of the SNAP household.
        entry = "is_snap_excluded_member"
        if has_input_for_period(person.simulation, entry, period):
            entered = entered_by_person(person, entry, period)
            outside_snap = where(entered, person(entry, period), outside_snap)
        p = parameters(period).gov.states.id.tax.income.credits.grocery
        status = person("immigration_status", period.this_year)
        undocumented = status == status.possible_values.UNDOCUMENTED
        # Incarcerated people are not eligible for the grocery credit
        return (
            ~person("is_incarcerated", period)
            & ~(snap_received & ~outside_snap)
            & ~(undocumented & p.undocumented_excluded)
        )
