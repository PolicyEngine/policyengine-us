from policyengine_us.model_api import *


class mn_msa_restaurant_meals_continuous(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid continuous restaurant meal allowance status"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129636",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002318&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Enter true only if the recipient received this allowance on June 1, 1990 "
        "and has not since lost it for a meal change or a full calendar month off "
        "MSA. A break permanently ends entitlement."
    )
