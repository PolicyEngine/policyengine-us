from policyengine_us.model_api import *


class mn_msa_additional_diet_allowance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid approved allowance for additional diets"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002312"
    documentation = (
        "For more than two prescribed diets, enter only the approved monthly "
        "amount for additional nonoverlapping groups after the agency has "
        "resolved overlaps and conflicts. Exclude any amounts already covered "
        "by the first two diets or another funding source."
    )
