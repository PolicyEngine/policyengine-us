from policyengine_us.model_api import *


class mo_ccs_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Currently enrolled in Missouri Child Care Subsidy"
    defined_for = StateCode.MO
    reference = "https://www.law.cornell.edu/regulations/missouri/5-CSR-25-200-060"


class mo_ccs_renewal_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    label = "Missouri Child Care Subsidy renewal month"
    documentation = "First month of the next 12-month term as YYYYMM, or -1 if unknown."
    defined_for = StateCode.MO
    reference = "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21"
