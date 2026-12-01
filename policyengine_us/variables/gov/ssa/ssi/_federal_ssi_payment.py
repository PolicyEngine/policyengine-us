from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_living_arrangement import (
    MISSPLivingArrangement,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp.pa_ssp_living_arrangement import (
    PASSPLivingArrangement,
)


# First year with the modeled categories and rates needed by each lookup.
_SUPPLEMENTS = {
    "CA": (2025, "ca_state_supplement_person"),
    "DC": (2025, "dc_ossp"),
    "DE": (2025, "de_ssp"),
    "HI": (2025, "hi_oss"),
    "IA": (2026, "ia_ssa_federal"),
    "MI": (2025, "mi_ssp_person"),
    "MT": (2026, "mt_ssp"),
    "NJ": (2026, "nj_ssp"),
    "NV": (2025, "nv_oss"),
    "PA": (2026, "pa_ssp"),
    "VT": (2026, "vt_aabd_federal"),
}


def positive_federal_ssi(person, period):
    """Federal entitlement before payment rounding and the minimum."""
    return max_(person("uncapped_ssi", period), 0)


def _utah_supplement_category(person, period):
    # Utah DWS 205-10 (April 2004–December 2013) and SSA's Utah payment
    # table: federal code B or an eligible couple in code A.
    arrangement = person("ssi_federal_living_arrangement", period)
    a = SSIFederalLivingArrangement
    return (arrangement == a.ANOTHER_PERSONS_HOUSEHOLD) | (
        (arrangement == a.OWN_HOUSEHOLD)
        & person("ssi_couple_computation_applies", period)
    )


def _federal_supplement_category(person, period, state):
    if state == "MI":
        category = person("mi_ssp_payment_category", period)
        m = MISSPLivingArrangement
        return (
            (category == m.DOMICILIARY_CARE)
            | (category == m.PERSONAL_CARE)
            | (category == m.HOME_FOR_AGED)
            | (category == m.INSTITUTION)
        )
    if state == "PA":
        category = person("pa_ssp_living_arrangement", period)
        p = PASSPLivingArrangement
        return (category == p.DOMICILIARY_CARE) | (category == p.PERSONAL_CARE)
    return True


def has_federally_administered_supplement(
    person, period, parameters, candidates, rounded=None
):
    """Find recipients with an SSA-paid award for the month."""
    state = person.household("state_code_str", period.this_year)
    p = parameters(period).gov.ssa.ssi
    states = getattr(p, "federally_administered_state_supplements", None)
    potential = rounded is not None
    if states is None:
        # Only Texas has verified standalone coverage in this interval.
        return candidates & (state != "TX") if potential else np.zeros_like(candidates)

    has_supplement = (
        candidates & np.isin(state, states) if potential else np.zeros_like(candidates)
    )
    if (
        potential
        and "UT" in states
        and period.start.date >= date(2004, 4, 1)
        and np.any(candidates & (state == "UT"))
    ):
        has_supplement = where(
            state == "UT",
            candidates & _utah_supplement_category(person, period),
            has_supplement,
        )

    lookups = [
        (code, variable, candidates & (state == code))
        for code, (year, variable) in _SUPPLEMENTS.items()
        if code in states and period.start.year >= year
    ]
    lookups = [
        (code, variable, mask) for code, variable, mask in lookups if np.any(mask)
    ]
    if not lookups:
        return has_supplement

    if not potential:
        return _modeled_awards(person, period, lookups, has_supplement)

    # The state award uses the federal share before the combined minimum.
    # Evaluate registered variables with that share and hypothetical take-up.
    simulation = person.simulation
    federal_payment = (
        person("ssi", period)
        if has_input_for_period(simulation, "ssi", period)
        else rounded
    )
    branch_name = f"{simulation.branch_name}_ssi_supplement_on_take_up"
    try:
        branch = get_override_branch(
            simulation,
            branch_name,
            period,
            {
                "ssi": federal_payment,
                "takes_up_ssi_if_eligible": (
                    period.this_year,
                    np.ones_like(candidates),
                ),
            },
        )
        award_person = branch.get_variable_population("ssi")
        return _modeled_awards(award_person, period, lookups, has_supplement)
    finally:
        simulation.branches.pop(branch_name, None)


def _modeled_awards(person, period, lookups, has_supplement):
    for code, variable, state_candidates in lookups:
        eligible_category = state_candidates & _federal_supplement_category(
            person, period, code
        )
        supplement = (
            person(variable, period) > 0 if np.any(eligible_category) else False
        )
        has_supplement = where(
            state_candidates, eligible_category & supplement, has_supplement
        )
    return has_supplement
