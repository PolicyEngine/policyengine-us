from policyengine_us.model_api import *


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
        # Rule 771.03 asks whether the individual received SNAP. These members
        # can't be part of the SNAP household.
        outside_snap = person("is_snap_ineligible_student", period) | ~person(
            "is_snap_immigration_status_eligible", period
        )
        # If that leaves nobody, the reported SNAP must be their own.
        outside_snap &= person.spm_unit.any(~outside_snap)
        p = parameters(period).gov.states.id.tax.income.credits.grocery
        status = person("immigration_status", period.this_year)
        undocumented = status == status.possible_values.UNDOCUMENTED
        # Incarcerated people are not eligible for the grocery credit
        return (
            ~person("is_incarcerated", period)
            & ~(snap_received & ~outside_snap)
            & ~(undocumented & p.undocumented_excluded)
        )
