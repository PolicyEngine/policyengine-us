from policyengine_us.model_api import *


class wa_eceap_meets_basic_food_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Washington ECEAP Basic Food requirement"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # PDF pages 6, 9
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=6",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.578",
    )

    # Candidate: us-wa:eceap-2024-basic-food-start
    def formula_2024_11_01(person, period):
        # Basic Food also includes Washington's state Food Assistance
        # Program. Only federal SNAP has model inputs.
        spm_unit = person.spm_unit
        return (
            spm_unit("is_snap_eligible", period)
            | (spm_unit("snap", period) > 0)
            | spm_unit("receives_snap", period)
        )
