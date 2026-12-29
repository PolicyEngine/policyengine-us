from policyengine_us.model_api import *


class after_school_expenses(Variable):
    value_type = float
    entity = Person
    label = "After school childcare expenses"
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
    unit = USD
    documentation = (
        "Separately billed after-school care, before subsidies. "
        "For household SPM calculations, enter regular care costs before "
        "subsidies in spm_unit_pre_subsidy_childcare_expenses; the SPM does "
        "not read person-level pre_subsidy_childcare_expenses as the regular "
        "bill. Enter after-school costs before subsidies in "
        "after_school_expenses. The SPM expense subtracts modeled subsidies "
        "from the combined bills. To set the capped work and child care "
        "expense directly, supply spm_unit_capped_work_childcare_expenses; in "
        "a simulation with more than one SPM unit, supply it for every unit, "
        "because a value given for one unit sets the others to zero."
    )
