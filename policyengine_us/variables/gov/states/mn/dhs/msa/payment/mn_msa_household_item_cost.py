from policyengine_us.model_api import *


class mn_msa_household_item_cost(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid uncovered household item cost"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128737",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129633",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002309&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Report the approved repair or replacement expense after other funding for "
        "the item, only in the payment month."
    )

    def formula(person, period):
        # A single expense must not carry over to the next month.
        return 0
