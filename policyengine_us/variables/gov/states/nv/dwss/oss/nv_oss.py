from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    ssi_state_supplement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class nv_oss(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Nevada Optional State Supplementation"
    defined_for = StateCode.NV
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415055#i2b",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415056#i2b",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#i",
        "https://www.leg.state.nv.us/NRS/NRS-422A.html#NRS422ASec070",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-2025.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430#d",
        "https://secure.ssa.gov/poms.nsf/lnx/0502005030#g",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001005",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001010",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.oss.payment
        arrangement = person("nv_oss_living_arrangement", period)
        category = person("ssi_category", period.this_year)
        couple_rate = p.couple[arrangement][category]
        # From 2017 through 2023, each mixed-category row within an arrangement
        # equals the higher same-category rate. In other years the shared
        # helper's average gives the published totals (SI 01415.048, .055 and
        # .056 I.2.b).
        if p.higher_couple_rate_applies:
            spouse = _ssi_spouse_index(person, period)
            row = max_(spouse, 0)
            same_setting = (spouse >= 0) & (arrangement == arrangement[row])
            joint = person("ssi_couple_computation_applies", period)
            couple_rate = where(
                joint & same_setting,
                max_(couple_rate, couple_rate[row]),
                couple_rate,
            )
        # SSA administers Nevada's supplement, so federal rounding applies.
        # Every Nevada couple rate is at least the individual rate, so spouse
        # deeming compares against the couple rate (SI 01320.430 D.3.b).
        # NOTE: couples living apart in different Nevada arrangements cannot
        # be modeled, because the federal framework has no living-apart status.
        return ssi_state_supplement(
            person,
            period,
            parameters,
            p.individual[arrangement][category],
            couple_rate,
        )
