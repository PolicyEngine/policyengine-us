from policyengine_us.model_api import *


class ca_ui_gross_weekly_earnings(Variable):
    """Gross earnings payable for personal services in a claimed week under
    CUIC §§ 1252 and 1279, before the statutory disregard. The input excludes
    payments to city elected officials and specified National Guard or
    reserve duty payments under § 1279(c). Stored annually as a weekly figure,
    assumed constant across claimed weeks. PolicyEngine cannot derive weekly
    earnings from annual data, so this is a direct input. Defaults to zero.
    """

    value_type = float
    entity = Person
    label = "California UI gross weekly earnings"
    documentation = "Stored at the annual definition period but holds a weekly figure."
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1252.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1279.",
        "https://edd.ca.gov/en/UIBDG/Total_and_Partial_Unemployment_TPU_5",
    )
