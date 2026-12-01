from policyengine_us.model_api import *


class dc_power_has_disqualifying_benefits(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Is receiving disqualifying benefits under DC Program on Work, Employment, and Responsibility (POWER)"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.75#(b)",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        sources = parameters(year).gov.states.dc.dhs.power.disqualifying_benefits
        return add(spm_unit, year, sources) != 0

    def formula_1999_04_20(spm_unit, period, parameters):
        sources = parameters(period).gov.states.dc.dhs.power.disqualifying_benefits
        return add(spm_unit, period, sources) != 0
