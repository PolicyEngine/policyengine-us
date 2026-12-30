from policyengine_us.model_api import *


class MNMSAHomeRepairType(Enum):
    NONE = "No covered repair"
    OWNER_REPAIR = "Other covered repair to the owner-occupied home"
    OWNER_COOLING = "Cooling system in the owner-occupied home"
    TENANT_DEVICE = "Heating or cooling device owned and provided by the tenant"


class mn_msa_home_repair_type(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid type of approved repair"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSAHomeRepairType
    default_value = MNMSAHomeRepairType.NONE
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128735",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129632",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=165170",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002306",
    )
    documentation = (
        "Enter a necessary, documented repair with a reasonable vendor estimate. "
        "OWNER_REPAIR covers a roof, foundation, wiring, heating including a "
        "chimney, water or sewer repair in the owner-occupied home. Use "
        "OWNER_COOLING for cooling. TENANT_DEVICE covers only a heating or cooling "
        "device that the renter owns and is fully responsible for providing."
    )
