from policyengine_us.model_api import *


class ca_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Cash Benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx",
    )

    adds = ["ca_tanf_payable_grant"]
