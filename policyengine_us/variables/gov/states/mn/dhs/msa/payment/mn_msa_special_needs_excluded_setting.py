from policyengine_us.model_api import *


class mn_msa_special_needs_excluded_setting(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid residence excludes community special needs"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129631",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_0023&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Report a nursing home, regional treatment center or group residential "
        "housing facility. From July 2017 this includes settings authorized for "
        "Housing Support. The existing diet setting input describes these same "
        "residences. A placement approval alone does not establish residence."
    )

    def formula(person, period):
        return person("mn_msa_diet_excluded_setting", period)
