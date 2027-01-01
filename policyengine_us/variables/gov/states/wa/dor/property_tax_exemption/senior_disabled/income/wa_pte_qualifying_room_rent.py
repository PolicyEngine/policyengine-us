from policyengine_us.model_api import *


class wa_pte_qualifying_room_rent(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.WA
    label = "Qualifying room rent received for the Washington property tax exemption"
    documentation = (
        "Enter annual gross rent received for living space in the claimed residence, "
        "before expenses. Report the total once per claim. Leave blank or enter -1 "
        "if unknown. The deduction starts in 2027."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",  # (2)(n)
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/6162-S.SL.pdf#page=6",
    )
