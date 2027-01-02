from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_left_school,
    dc_tanf_receives_ssi,
)


class dc_gac_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for DC General Assistance for Children (GAC) based on demographics"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(c)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
    )
    defined_for = "dc_pap_eligible_child"

    def formula(person, period, parameters):
        return ~person("is_related_to_head_or_spouse", period)

    def formula_1999_04_20(person, period, parameters):
        return (
            ~person("is_related_to_head_or_spouse", period)
            & ~person("dc_gac_is_caretaker", period)
            & ~dc_tanf_receives_ssi(person, period)
            & ~dc_tanf_left_school(person, period, parameters)
        )
