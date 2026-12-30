from policyengine_us.model_api import *


class mn_msa_pre_hospitalization_payment(Variable):
    value_type = float
    entity = Person
    label = (
        "Minnesota Supplemental Aid monthly payment immediately before hospitalization"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    documentation = (
        "Enter the recipient's share of the actual monthly community MSA "
        "payment, including any special needs already paid, for each month "
        "of the absence. Use the award under the community standard above "
        "the facility personal needs allowance. Exclude federal SSI. "
        "Zero means there is no prior "
        "community payment to continue."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2017/cite/256D.44#stat.256D.44.4",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.4",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128188",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128191",
    )
