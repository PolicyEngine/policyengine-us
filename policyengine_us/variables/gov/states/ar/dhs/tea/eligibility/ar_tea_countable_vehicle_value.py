from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    outside_minor_parent_application,
)


class ar_tea_countable_vehicle_value(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA countable vehicle value"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    documentation = (
        "Market value, on the first day of the month, of every vehicle except the "
        "one worth the most. Include the vehicles of the assistance unit and those "
        "of a parent or stepparent who lives with the child but is outside the "
        "unit, unless that parent receives SSI. When not entered, it is estimated "
        "from the household's vehicle count and total value as if all its vehicles "
        "were worth the same, and is zero if the SPM unit shares its household or "
        "if someone stays out of a minor parent's application, because the model "
        "can't tell whose vehicles they are."
    )
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52659&subChapterID=230&subPartID=7992&titleID=20",
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-12.1.24.pdf#page=71",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.resources
        household = spm_unit.household
        vehicles = household("household_vehicles_owned", period.this_year)
        total_value = household("household_vehicles_value", period.this_year)
        countable_vehicles = max_(vehicles - p.vehicle_exemption_count, 0)
        estimate = total_value / max_(vehicles, 1) * countable_vehicles
        unit_is_household = spm_unit.nb_persons() == household.nb_persons()
        everyone_applies = ~spm_unit.any(
            outside_minor_parent_application(spm_unit.members, period)
        )
        return where(unit_is_household & everyone_applies, max_(estimate, 0), 0)
