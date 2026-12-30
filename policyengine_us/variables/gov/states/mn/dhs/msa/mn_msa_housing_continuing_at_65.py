from policyengine_us.model_api import *


class mn_msa_housing_continuing_at_65(Variable):
    value_type = bool
    entity = Person
    label = (
        "Minnesota Supplemental Aid housing assistance continuing from before age 65"
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128757",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002324&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "The recipient is continuing a housing assistance award received before age "
        "65. All other housing requirements must still be met."
    )
