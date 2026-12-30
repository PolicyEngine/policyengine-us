from policyengine_us.model_api import *


class mn_msa_housing_voucher_requirement_unmet(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid unmet rental voucher application requirement"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128759",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128760",
    )
    documentation = (
        "Through December 2018, report true only if eligible for rental assistance "
        "and missing verification of an application or, for a closed waitlist, the "
        "signed undertaking to apply. No application is required for an ineligible "
        "client."
    )
