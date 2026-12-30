from policyengine_us.model_api import *


class mn_msa_household_item_repeat_exception(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid exception to the household item waiting period"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128737",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129633",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002309&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Enter true for repair or replacement due to damage, loss, normal wear and "
        "tear, or theft."
    )
