from policyengine_us.model_api import *


class dc_power_has_disqualifying_benefits(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Is receiving disqualifying benefits under DC Program on Work, Employment, and Responsibility (POWER)"
    definition_period = MONTH
    quantity_type = FLOW
    set_input = set_input_dispatch_by_period
    documentation = "A monthly flag. An annual calculation counts flagged months."
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.75#(b)",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        sources = parameters(year).gov.states.dc.dhs.power.disqualifying_benefits
        return add(spm_unit, year, sources) != 0

    # Apply the rule in the month that contains its April 20, 1999 effective date.
    def formula_1999_04_01(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        reports = simulation.get_holder("receives_tanf").get_input_periods(
            simulation.branch_name
        )
        if period in reports:
            receives_tanf = spm_unit("receives_tanf", period)
        else:
            receives_tanf = (spm_unit("dc_tanf", period) > 0) & spm_unit(
                "takes_up_tanf_if_eligible", period
            )

        person = spm_unit.members
        receives_unemployment = spm_unit.any(
            person("dc_power_receives_unemployment_compensation", period)
        )
        receives_ssi = person("dc_tanf_receives_ssi", period)
        # SSI excludes the individual. A remaining head or spouse can qualify.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period) | person(
            "dc_power_is_assistance_unit_head", period
        )
        ssi_disqualifies_unit = spm_unit.any(receives_ssi) & ~spm_unit.any(
            head_or_spouse & ~receives_ssi
        )

        return receives_tanf | receives_unemployment | ssi_disqualifies_unit
