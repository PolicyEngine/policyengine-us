from policyengine_us.model_api import *


class mn_msa_restaurant_meals_per_day(Variable):
    value_type = int
    entity = Person
    label = "Minnesota Supplemental Aid daily restaurant meals"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129636",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002318&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Number of meals eaten in a restaurant each day in the payment month."
    )
