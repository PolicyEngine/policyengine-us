from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    has_member_outside_grant,
)


class mn_mfip_snap_without_housing_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP for a Minnesota family without the MFIP housing assistance grant"
    documentation = (
        "The regular SNAP amount for a month without MFIP cash, if the family "
        "gets neither MFIP food nor the housing assistance grant. Calculated "
        "for families that can get the grant in some month of the year. SNAP "
        "counts a twelfth of the year's tanf amount, which can hold the grant of "
        "other months, so this leaves the grant out."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.26#stat.142G.26.3"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        year = period.this_year
        simulation = spm_unit.simulation
        p = parameters(period).gov.usda.snap
        # Without SNAP, or with emergency allotments that lift either choice to
        # the SNAP maximum, MFIP with the housing grant is always more.
        no_choice = p.abolish_snap or (
            p.emergency_allotment.allowed and p.emergency_allotment.in_effect.MN
        )
        abolished = parameters(year).gov.hhs.tanf.abolish_tanf
        if no_choice or abolished or has_input_for_period(simulation, "tanf", year):
            return 0
        takes_up_tanf = spm_unit("takes_up_tanf_if_eligible", year)
        compares = (
            any_month(spm_unit, year, ["mn_mfip_housing_assistance_grant_eligible"])
            & (spm_unit("mn_mfip", period) == 0)
            & takes_up_tanf
            & spm_unit("takes_up_snap_if_eligible", year)
            & ~has_member_outside_grant(spm_unit, period, parameters)
        )
        if not compares.any():
            return 0
        # SNAP counts tanf, and tanf holds the housing assistance grant, which
        # depends on this amount. So calculate SNAP in a branch in which tanf is
        # the year's MFIP cash alone.
        with temporary_override_branch(
            simulation,
            f"{simulation.branch_name}_mn_mfip_snap_{period}",
            period,
            {
                "tanf": (year, add(spm_unit, year, ["mn_mfip"]) * takes_up_tanf),
                "mn_mfip_food_assistance": np.zeros(spm_unit.count),
            },
        ) as branch:
            return where(compares, branch.calculate("snap_normal_allotment", period), 0)
