from policyengine_us.model_api import *


class il_ihwap_receives_qualifying_hud_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Receives qualifying HUD assistance at Illinois IHWAP application"
    definition_period = YEAR
    documentation = (
        "The household receives assistance at the time of its weatherization "
        "application through a qualifying means-tested housing program with "
        "an income limit at or below 80% of area median income. Illinois lists "
        "Community Development Block Grants, HOME Investment Partnerships, "
        "Lead Hazard Control and Healthy Homes, HUD multifamily assistance, "
        "public housing, HUD vouchers including HUD-VASH, and Low-Income "
        "Housing Tax Credit assistance."
    )
    reference = (
        "https://dceo.illinois.gov/communityservices/homeweatherization.html",
        "https://www.energy.gov/sites/default/files/2022-09/wpn-22-5_v3.pdf#page=3",
    )
