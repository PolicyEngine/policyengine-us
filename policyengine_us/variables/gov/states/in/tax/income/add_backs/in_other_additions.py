from policyengine_us.model_api import *


class in_other_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IN
    documentation = (
        "Indiana other add-backs reported on Form IT-40, Schedule 1, Line 6 "
        "(Other Add-Backs), entered as a positive amount, excluding items PolicyEngine calculates separately."
    )
    reference = (
        # 2025 IT-40 booklet, Schedule 1, PDF pages 13-16
        "https://forms.in.gov/Download.aspx?id=16915#page=13",
        # 2026 IT-40 booklet, Schedule 1, PDF pages 13-15
        "https://forms.in.gov/Download.aspx?id=17336#page=13",
    )
