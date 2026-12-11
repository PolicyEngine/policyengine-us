from policyengine_us.model_api import *


class sc_liheap_cooling_season_service(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Carolina LIHEAP one service is the cooling-season award"
    documentation = (
        "Whether a household limited to one nonemergency service in the "
        "program year takes it in the cooling season. A cooling-eligible "
        "household takes the cooling award when it applies in the cooling "
        "season or does not qualify for heating."
    )
    definition_period = YEAR
    defined_for = "sc_liheap_cooling_eligible"
    reference = (
        # PDF pages 4,26
        "https://liheapch.acf.gov/docs/2027/state-plans/SC_Plan_2027.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        # FY2027 plan item 1.1: "LIHEAP eligible households may receive one
        # service during the calendar year", and item 11.5: "one LIHEAP
        # assistance (either emergency or nonemergency)", up to 1,000 in the
        # heating season or 850 in the cooling season. Item 1.1 runs heating
        # and cooling "according to season", so the season of the
        # application, not the larger award, sets the service.
        season = spm_unit("sc_liheap_service_season", period)
        applies_in_cooling = season == season.possible_values.COOLING
        heating_eligible = spm_unit("sc_liheap_eligible", period)
        return applies_in_cooling | ~heating_eligible
