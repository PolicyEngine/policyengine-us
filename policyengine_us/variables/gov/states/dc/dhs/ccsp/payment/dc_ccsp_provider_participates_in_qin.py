from policyengine_us.model_api import *


class dc_ccsp_provider_participates_in_qin(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "The child's DC CCSP provider participates in the Quality Improvement Network"
    )
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/documents/FY27%20Subsidy%20Reimbursement%20Rates%20English_10.1.2026.pdf#page=3"
