from policyengine_us.model_api import *


class MichiganMedicaidShelterArea(Enum):
    AREA_I = "Shelter Area I"
    AREA_II = "Shelter Area II"
    AREA_III = "Shelter Area III"
    AREA_IV = "Shelter Area IV"
    AREA_V = "Shelter Area V"
    AREA_VI = "Shelter Area VI"


class mi_medicaid_ltss_shelter_area(Variable):
    value_type = Enum
    possible_values = MichiganMedicaidShelterArea
    default_value = MichiganMedicaidShelterArea.AREA_I
    entity = Person
    label = "Michigan Medicaid county shelter area"
    definition_period = MONTH
    documentation = (
        "Michigan Department of Health and Human Services (MDHHS) county "
        "shelter area (Areas I through VI) that sets the monthly Protected "
        "Income Level (PIL) for Group 2 Aged, Blind, and Disabled (ABD) "
        "Medically Needy spenddown under BEM 166 and RFT 240 (1-person "
        "monthly PILs: Area I $341, Area II $341, Area III $350, Area IV "
        "$375, Area V $391, Area VI $408). Defaults to AREA_I (the most "
        "conservative lowest threshold) when unspecified."
    )
    reference = (
        "https://dhhs.michigan.gov/OLMWEB/EX/RF/Public/RFT/240.pdf",
        "https://dhhs.michigan.gov/OLMWEB/EX/BP/Public/BEM/166.pdf",
    )
