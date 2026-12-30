from policyengine_us.model_api import *


class MNMSAHousingBasis(Enum):
    NONE = "No qualifying pathway"
    INSTITUTION_EXIT = "Relocation from an institution or intensive residential mental health treatment"
    PERSONAL_CARE = "Eligible for personal care services"
    WAIVER_HOME = "Waiver services at home without unrelated provider control"
    WAIVER_PROVIDER_CONTROLLED = (
        "Waiver services in a home controlled by an unrelated service provider"
    )
    HOUSING_SUPPORT_EXIT = "Transition from Housing Support to MSA housing assistance"


class mn_msa_housing_basis(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid housing assistance pathway"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSAHousingBasis
    default_value = MNMSAHousingBasis.NONE
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/laws/2017/1/6/#laws.2.20.0",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128757",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128758",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128760",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128762",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=142766",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002324&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Report a qualifying pathway for the month after any required move. Use "
        "PERSONAL_CARE for eligibility for personal care assistance or its "
        "Community First Services and Supports successor. The waiver paths require "
        "actual services in an owned or rented home. When several paths apply, "
        "report one valid for the payment month. A transition from Housing Support "
        "includes a documented switch in community funding."
    )
