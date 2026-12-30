from policyengine_us.model_api import *


class mn_msa_maintains_home_during_hospitalization(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid recipient maintains a community home during hospitalization"
    definition_period = MONTH
    defined_for = StateCode.MN
    documentation = (
        "The recipient incurs expenses to maintain the home they left "
        "during hospitalization. The recipient or spouse must rent or own "
        "that home. Before July 2017, a group residential housing facility "
        "could not qualify as the home."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.4",
        "https://www.revisor.mn.gov/laws/2017/1/6/#laws.2.19.0",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.4",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_001409",
    )
