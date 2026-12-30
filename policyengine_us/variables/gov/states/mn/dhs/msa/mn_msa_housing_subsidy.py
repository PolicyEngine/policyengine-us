from policyengine_us.model_api import *


class mn_msa_housing_subsidy(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid housing costs limited by subsidy"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128757",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002324&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "A federal or state housing subsidy limits the unit’s shelter costs to a "
        "percentage of gross income. The statute specifies this condition. The "
        "Combined Manual describes a broader rental assistance exclusion."
    )
