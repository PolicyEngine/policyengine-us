from policyengine_us.model_api import *


class in_civil_service_annuity_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana civil service annuity deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule 2 code 601. Only the survivor portion of the annuity is "
        "exempt from the age requirement for a surviving spouse."
    )
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-3.7",
        # 2025 and 2026 booklets, PDF pages 19-20
        "https://forms.in.gov/Download.aspx?id=16915#page=19",
        "https://forms.in.gov/Download.aspx?id=17336#page=19",
    )
    defined_for = StateCode.IN

    adds = ["in_civil_service_annuity_deduction_person"]
