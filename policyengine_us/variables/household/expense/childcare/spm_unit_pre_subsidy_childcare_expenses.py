from policyengine_us.model_api import *


class spm_unit_pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit pre subsidy child care expenses"
    documentation = (
        "In a household calculation, the price of care before any subsidy. "
        "For the SPM, enter regular bills here and additional bills in "
        "after_school_expenses or mn_ccap_registration_fee. "
        "Datasets fill it from the ASEC's SPM_CHILDCAREXPNS, what parents "
        "reported spending on child care, which "
        "spm_unit_capped_work_childcare_expenses reads as what they paid after "
        "any subsidy."
    )
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
    unit = USD
