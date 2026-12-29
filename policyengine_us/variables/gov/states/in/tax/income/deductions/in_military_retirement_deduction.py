from policyengine_us.model_api import *


class in_military_retirement_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana military retirement deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-2-4",
        # 2025 IT-40 booklet, deduction 632
        "https://forms.in.gov/Download.aspx?id=16915#page=22",
        # 2026 IT-40 booklet, deduction 632
        "https://forms.in.gov/Download.aspx?id=17336#page=21",
        "https://www.in.gov/dor/files/ib27.pdf",
    )
    defined_for = StateCode.IN

    adds = ["in_military_retirement_deduction_person"]
