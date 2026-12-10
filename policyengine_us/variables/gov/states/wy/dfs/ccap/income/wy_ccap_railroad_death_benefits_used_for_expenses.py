from policyengine_us.model_api import *


class wy_ccap_railroad_death_benefits_used_for_expenses(Variable):
    value_type = float
    entity = Person
    label = "Wyoming child care railroad death benefits used for last illness or burial"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    documentation = (
        "Report the part of a railroad lump-sum death benefit applied to the "
        "deceased person's last illness and burial expenses. Include the full "
        "payment in gross and nonretroactive railroad benefits."
    )
    calculate_output = calculate_output_divide
    reference = (
        "https://rules.wyo.gov/DownloadFile.aspx?source_id=24638&source_type_id=81&doc_type_id=110&include_meta_data=Y&file_type=pdf&filename=24638.pdf&token=189087205215053222164006221008072207044097222254",
    )
