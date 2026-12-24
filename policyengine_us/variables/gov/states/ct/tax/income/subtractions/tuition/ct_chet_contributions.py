from policyengine_us.model_api import *


class ct_chet_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut CHET contributions"
    documentation = (
        "Current-year contributions by the taxpayer and, on joint returns, "
        "their spouse to Connecticut Higher Education Trust (CHET) accounts. "
        "Exclude tuition expenses and contributions to other states' 529 plans."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_229.htm#sec_12-701a"
