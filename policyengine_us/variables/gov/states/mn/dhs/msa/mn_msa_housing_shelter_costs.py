from policyengine_us.model_api import *


class mn_msa_housing_shelter_costs(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid monthly housing assistance shelter costs"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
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
        "Enter the monthly shelter costs incurred by the MSA assistance unit, "
        "including actual utility expenses where available. Report the total for "
        "spouses together on each record, excluding unrelated co-residents and "
        "before the MSA housing allowance."
    )
