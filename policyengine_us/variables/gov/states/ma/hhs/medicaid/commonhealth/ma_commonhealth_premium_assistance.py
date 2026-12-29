from policyengine_us.model_api import *


class ma_commonhealth_premium_assistance(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MA
    label = "Approved monthly MassHealth CommonHealth premium assistance"
    documentation = (
        "Enter the member's allocated award from the MassHealth approval "
        "notice after the agency reviews plan eligibility, employer payments "
        "and cost effectiveness under 130 CMR 506.012. Enter each month's "
        "amount once, even if several policies cover the member."
    )
    reference = (
        # PDF pages 9, 13-15
        "https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=9",
        "https://www.mass.gov/info-details/masshealth-premium-assistance-pa",
    )

    def formula(person, period, parameters):
        return 0
