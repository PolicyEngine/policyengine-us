from policyengine_us.model_api import *


class mn_msa_home_repair_cost(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid approved home repair expense"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128735",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129632",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=165170",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002306",
    )
    documentation = (
        "Enter the verified expense in the payment month, including approved "
        "estimate charges. For direct vendor payment the work must be complete. "
        "Report the expense only once for a shared home."
    )

    def formula(person, period):
        # A single expense must not carry over to the next month.
        return 0
