from policyengine_us.model_api import *


class dc_gac_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC)"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)"
    defined_for = "dc_gac_income_eligible"

    def formula(spm_unit, period, parameters):
        # Before the permanent law, the caretaker could join the unit.
        return spm_unit.any(
            spm_unit.members("dc_gac_eligible_child", period)
        ) & spm_unit("dc_tanf_resources_eligible", period)

    def formula_1999_04_20(spm_unit, period, parameters):
        person = spm_unit.members
        children = person("dc_gac_eligible_child", period)
        minor_head = (
            children
            & person("dc_gac_is_minor", period)
            & person("dc_gac_is_assistance_unit_head", period)
        )
        return (
            spm_unit.any(children)
            & ~spm_unit.any(minor_head)
            & spm_unit("dc_gac_resources_eligible", period)
        )
