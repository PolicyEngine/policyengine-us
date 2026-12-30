from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dhs.msa.payment.mn_msa_special_diet import (
    MNMSASpecialDiet,
)


class mn_msa_second_special_diet(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid second prescribed special diet"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSASpecialDiet
    default_value = MNMSASpecialDiet.NONE
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002312",
    )
    documentation = (
        "Enter a second verified prescription that qualifies under the same "
        "rules as the first, including no other funding for the diet. Specify "
        "how the two sets of dietary components relate."
    )
