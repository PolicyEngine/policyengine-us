from policyengine_us.model_api import *


class mn_msa_hospitalization_certified(Variable):
    value_type = bool
    entity = Person
    label = (
        "Minnesota Supplemental Aid recipient has a certified temporary hospitalization"
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    documentation = (
        "Enter true for each month the recipient is away from home due to "
        "hospitalization for illness and an authorized practitioner certifies "
        "both an expected absence of at most three months and a return to "
        "independent living. The 2017 amendments expanded certification from "
        "physicians to include advanced practice registered nurses and physician "
        "assistants. Continued community SSI alone does not establish this."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.4",
        "https://www.revisor.mn.gov/laws/2017/0/59/#laws.0.12.0",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.4",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128191",
    )
