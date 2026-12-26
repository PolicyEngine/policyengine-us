from policyengine_us.model_api import *


class mn_mfip_has_rent_subsidy(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family has a federal rent subsidy"
    documentation = (
        "An entered voucher or public housing, or housing assistance that the "
        "model itself gives the family."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        entered = spm_unit("receives_housing_assistance", period) | spm_unit.household(
            "is_in_public_housing", period
        )
        # Housing assistance counts tanf, and tanf holds the MFIP housing
        # assistance grant, which depends on this. So calculate it in a branch in
        # which tanf is the year's MFIP cash alone. The grant could only lower it.
        simulation = spm_unit.simulation
        cash = add(spm_unit, period, ["mn_mfip"]) * spm_unit(
            "takes_up_tanf_if_eligible", period
        )
        with temporary_override_branch(
            simulation,
            f"{simulation.branch_name}_mn_mfip_rent_{period}",
            period,
            {"tanf": cash},
        ) as branch:
            return entered | (branch.calculate("housing_assistance", period) > 0)
