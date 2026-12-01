from policyengine_us.model_api import *


class ar_tea_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arkansas TEA resources eligible"
    definition_period = MONTH
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52659&subChapterID=230&subPartID=7992&titleID=20"
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)

        total_value = spm_unit("ar_tea_total_vehicle_value", period)
        highest_value = spm_unit("ar_tea_highest_vehicle_value", period)
        has_reported_values = (total_value != -1) & (highest_value != -1)
        exempt_value = where(p.vehicle_exemption_count > 0, max_(highest_value, 0), 0)
        reported_countable_value = total_value - exempt_value

        # Annual household totals can estimate the value only when the
        # assistance unit covers the whole household.
        vehicle_count = spm_unit.household("household_vehicles_owned", period.this_year)
        vehicle_value = spm_unit.household("household_vehicles_value", period.this_year)
        average_vehicle_value = vehicle_value / max_(vehicle_count, 1)
        countable_vehicle_count = max_(vehicle_count - p.vehicle_exemption_count, 0)
        unit_is_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        estimated_countable_value = where(
            unit_is_household, average_vehicle_value * countable_vehicle_count, 0
        )
        countable_vehicle_value = where(
            has_reported_values, reported_countable_value, estimated_countable_value
        )
        resources = cash_assets + max_(countable_vehicle_value, 0)
        return np.round(resources, 2) <= p.limit
