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
        vehicle_count = spm_unit.household("household_vehicles_owned", period.this_year)
        vehicle_value = spm_unit.household("household_vehicles_value", period.this_year)

        # Estimate each vehicle's market value from the household total and count.
        average_vehicle_value = vehicle_value / max_(vehicle_count, 1)
        countable_vehicle_count = max_(vehicle_count - p.vehicle_exemption_count, 0)
        resources = cash_assets + average_vehicle_value * countable_vehicle_count
        return resources <= p.limit
