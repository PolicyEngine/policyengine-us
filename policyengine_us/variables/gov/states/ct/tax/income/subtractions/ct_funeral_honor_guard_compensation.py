from policyengine_us.model_api import *


class ct_funeral_honor_guard_compensation(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut qualifying funeral honor guard compensation"
    documentation = (
        "Compensation received by the taxpayer (and spouse on a joint return) "
        "for funeral honor guard detail under Conn. Gen. Stat. § 27-76, "
        "to the extent included in their federal gross income. Include the "
        "compensation in the applicable federal income inputs as well."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_504.htm#sec_27-76",
        "https://www.cga.ct.gov/2026/act/pa/pdf/2026PA-00035-R00HB-05406-PA.pdf#page=34",
    )
