from policyengine_us.model_api import *


class ia_other_additions(Variable):
    value_type = float
    entity = Person
    label = "Iowa other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Iowa other additions to taxable income reported on Form IA 1040 from 2023, "
        "Schedule 1, Line 11, Column A; before 2023, IA 1040 Line 14, entered as a positive amount, "
        "excluding miscellaneous income and strike benefits, which PolicyEngine "
        "already includes. From 2026 also exclude the FirstHome Iowa part of "
        "Line 11, code h, which PolicyEngine reads from its own input, and the "
        "Line 11, code bb add-back of attorney loan repayment assistance, which "
        "PolicyEngine nets against the Line 19, code qq subtraction."
    )
    # PDF pages 69-71 and 20-22
    reference = (
        "https://revenue.iowa.gov/media/4435/download?inline=#page=69",
        "https://revenue.iowa.gov/media/2721/download?inline#page=20",
    )
