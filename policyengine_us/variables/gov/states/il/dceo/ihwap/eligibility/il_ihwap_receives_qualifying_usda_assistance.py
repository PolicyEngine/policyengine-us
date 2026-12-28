from policyengine_us.model_api import *


class il_ihwap_receives_qualifying_usda_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Receives qualifying USDA assistance at Illinois IHWAP application"
    definition_period = YEAR
    documentation = (
        "The household receives assistance at the time of its weatherization "
        "application through a qualifying USDA means-tested housing program "
        "with an income limit at or below 80% of area median income. "
        "Illinois lists Section 521 Rental Assistance, Section 502 Direct "
        "Home Purchase, Section 533 Housing Preservation Grants, and "
        "Section 504 Home Repair."
    )
    reference = (
        "https://dceo.illinois.gov/communityservices/homeweatherization.html",
        "https://www.energy.gov/sites/default/files/2024-12/wap-wpn-25-4.pdf#page=3",
    )
