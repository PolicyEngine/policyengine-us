from policyengine_us.model_api import *


class DCCCSPCapitalQualityDesignation(Enum):
    DEVELOPING = "Developing"
    PROGRESSING = "Progressing"
    PRELIMINARY = "Preliminary"
    QUALITY = "Quality"
    HIGH_QUALITY = "High-Quality"


class dc_ccsp_provider_capital_quality_designation(Variable):
    value_type = Enum
    entity = Person
    possible_values = DCCCSPCapitalQualityDesignation
    default_value = DCCCSPCapitalQualityDesignation.DEVELOPING
    definition_period = MONTH
    label = "DC Child Care Subsidy Program provider Capital Quality designation"
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/documents/FY27%20Subsidy%20Reimbursement%20Rates%20English_10.1.2026.pdf"
