from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    ssi_state_supplement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def vt_aabd_supplement(person, period, parameters, state_administered):
    """Vermont supplement paid by the state or by SSA, zero for the other's cases.

    Rule 2761: "All living arrangements are federally administered except for a
    residential care home with limited nursing care, level III, which is
    state-administered (rule 2764.2)."
    """
    p = parameters(period).gov.states.vt.dcf.aabd.amount
    arrangement = person("vt_aabd_living_arrangement", period)
    la = arrangement.possible_values
    limited_nursing = arrangement == la.RESIDENTIAL_CARE_LEVEL_III_LIMITED_NURSING
    administered = limited_nursing if state_administered else ~limited_nursing
    # Rule 2761 defines a couple as spouses who "live in the same household or
    # facility", so a resident of a limited-nursing home whose spouse lives
    # elsewhere is paid as an individual, and so is the spouse.
    spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
    joint = person("ssi_couple_computation_applies", period) & (
        limited_nursing == limited_nursing[spouse]
    )
    # NOTE: A spouse who declines SSI still makes a joint claim (issue 10243).
    return administered * ssi_state_supplement(
        person,
        period,
        parameters,
        p.individual[arrangement],
        p.couple[arrangement],
        # SSA's rounding and $1 minimum apply only to payments SSA makes.
        federal_payment_rules=not state_administered,
        joint=joint,
        # Every arrangement waits for the first month that SSI pays.
        federal_payment_timing=True,
    )
