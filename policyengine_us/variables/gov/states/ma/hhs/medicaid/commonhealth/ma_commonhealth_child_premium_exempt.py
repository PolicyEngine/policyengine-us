from policyengine_us.model_api import *


class ma_commonhealth_child_premium_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Child has a verified CommonHealth premium exemption"
    documentation = (
        "Report exemptions under 130 CMR 506.011(J), including foster care, "
        "hospice, verified tribal eligibility and the quarterly cost-sharing "
        "limit. Report a parent's or guardian's paid subsidized plan for each "
        "affected child. Age, pregnancy and family income are tested separately."
    )
    # PDF pages 11-12
    reference = "https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=11"

    def formula(person, period, parameters):
        return False
