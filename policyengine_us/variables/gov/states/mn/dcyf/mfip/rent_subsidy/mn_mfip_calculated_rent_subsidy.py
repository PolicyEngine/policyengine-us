from policyengine_us.model_api import *


class mn_mfip_calculated_rent_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal rent subsidy that the model knows for a Minnesota family"
    documentation = (
        "The year's housing assistance, entered or calculated by the model, if the "
        "family gets its whole MFIP cash and no MFIP housing assistance grant."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        # Housing assistance counts tanf. The cash and the housing assistance
        # grant in tanf depend on this amount. So calculate it in a branch in
        # which tanf is the year's MFIP cash before a rent subsidy counts.
        simulation = spm_unit.simulation
        cash = add(spm_unit, period, ["mn_mfip_cash_before_rent_subsidy"]) * spm_unit(
            "takes_up_tanf_if_eligible", period
        )
        with temporary_override_branch(
            simulation,
            f"{simulation.branch_name}_mn_mfip_rent_{period}",
            period,
            {"tanf": cash},
        ) as branch:
            return branch.calculate("housing_assistance", period)
