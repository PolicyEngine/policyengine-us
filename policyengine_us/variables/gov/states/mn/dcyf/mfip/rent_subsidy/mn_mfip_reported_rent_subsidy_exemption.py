from policyengine_us.model_api import *


class MNMFIPRentSubsidyExemption(Enum):
    NOT_STATED = "Not stated"
    EXEMPT = "Exempt: MFIP counts nothing of the family's rent subsidy"
    NOT_EXEMPT = "Not exempt: MFIP counts $50 of the family's rent subsidy"


class mn_mfip_reported_rent_subsidy_exemption(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = MNMFIPRentSubsidyExemption
    default_value = MNMFIPRentSubsidyExemption.NOT_STATED
    label = "Reported exemption from Minnesota MFIP's $50 rent subsidy rule"
    documentation = (
        "Supply this for a family with a rent subsidy. A family is exempt if a "
        "member is aged 60 or older, if a certified illness or incapacity severely "
        "limits a caregiver's work, or if a caregiver is needed at home to care for "
        "somebody. A subsidy that the federal housing department doesn't pay never "
        "counts: supply EXEMPT for it too. As long as it isn't stated, the model "
        "takes a family as exempt if its ages or disability entries show it. Any "
        "other family with a rent subsidy keeps its whole MFIP cash and the regular "
        "SNAP calculation, without the housing assistance grant."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6"
    defined_for = StateCode.MN
