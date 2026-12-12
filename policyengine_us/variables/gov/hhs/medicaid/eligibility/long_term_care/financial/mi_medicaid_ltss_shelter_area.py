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
        "Medically Needy spenddown under MCL 400.106(1)(b)(iii), FY26 2025 "
        "PA 22 § 1605, BEM 166, RFT 210, and RFT 240 (1-person monthly PILs "
        "effective Dec. 1, 2024: Area I $363, Area II $363, Area III $363, "
        "Area IV $375, Area V $391, Area VI $408, enforcing the statutory "
        "100% 1-person FIP payment standard floor over un-updated 2013 RFT "
        "240 figures $341/$341/$350 for Areas I-III). Defaults to AREA_I "
        "(the most conservative lowest threshold) when unspecified."
    )
    reference = (
        "https://dhhs.michigan.gov/OLMWEB/EX/RF/Public/RFT/240.pdf",
        "https://dhhs.michigan.gov/OLMWEB/EX/BP/Public/BEM/166.pdf",
    )
