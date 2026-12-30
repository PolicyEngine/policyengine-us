from policyengine_us.model_api import *


class mn_msa_temporary_absence_applies(Variable):
    value_type = bool
    entity = Person
    label = (
        "Minnesota Supplemental Aid community payment continues during hospitalization"
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2017/cite/256D.44#stat.256D.44.4",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.4",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128648",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=163373",
    )

    def formula(person, period):
        return (
            person("mn_msa_hospitalization_certified", period)
            & person("mn_msa_maintains_home_during_hospitalization", period)
            & (person("mn_msa_pre_hospitalization_payment", period) > 0)
        )
