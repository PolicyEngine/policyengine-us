from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.state_supplement.ca_state_supplement_person import (
    ca_state_supplement_person,
)
from policyengine_us.variables.gov.states.ia.hhs.ssa.ia_ssa_federal import (
    ia_ssa_federal,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_living_arrangement import (
    MISSPLivingArrangement,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp.pa_ssp import pa_ssp
from policyengine_us.variables.gov.states.ri.dhs.ssp.ri_ssp import ri_ssp


# First year with the modeled categories and rates needed by each lookup.
_SUPPLEMENT_START_YEAR = {
    "CA": 2025,
    "DC": 2025,
    "DE": 2025,
    "HI": 2025,
    "IA": 2026,
    "MI": 2025,
    "MT": 2026,
    "NJ": 2026,
    "NV": 2026,
    "PA": 2026,
    "RI": 2026,
    "VT": 2026,
}

_SUPPLEMENT_VARIABLE = {
    "DC": "dc_ossp",
    "DE": "de_ssp",
    "HI": "hi_oss",
    "MT": "mt_ssp",
    "NJ": "nj_ssp",
    "NV": "nv_oss",
    "VT": "vt_aabd_federal",
}


def positive_federal_ssi(person, period):
    """Federal entitlement before payment rounding and the minimum."""
    payment = person("uncapped_ssi", period)
    if np.any((payment > 0) & (payment < 0.001)) and not has_input_for_period(
        person.simulation, "uncapped_ssi", period
    ):
        # Countable income can land one stored unit below the benefit rate
        # at exact break-even. Use the rate's precision at the subtraction.
        rate = person("ssi_amount_if_eligible", period)
        payment = where(payment <= np.spacing(rate), 0, payment)
    return max_(payment, 0)


def has_federally_administered_supplement(
    person, period, parameters, needs_minimum, rounded
):
    """Find the federally paid award for recipients near the payment minimum."""
    state = person.household("state_code_str", period.this_year)
    p = parameters(period).gov.ssa.ssi
    states = getattr(p, "federally_administered_state_supplements", None)
    if states is None:
        # SSA identifies Texas's program as state-administered from its
        # September 1999 inception. Other early schedules lack coverage.
        return state != "TX"

    has_supplement = np.isin(state, states)
    for code in states:
        recipients = needs_minimum & (state == code)
        start_year = _SUPPLEMENT_START_YEAR.get(code)
        if (
            start_year is None
            or period.start.year < start_year
            or not np.any(recipients)
        ):
            continue

        if code in _SUPPLEMENT_VARIABLE:
            supplement = person(_SUPPLEMENT_VARIABLE[code], period)
        elif code == "MI":
            # POMS SI 01415.058 G lists only the care and institution
            # categories. Each pays a positive rate to an SSI recipient.
            category = person("mi_ssp_payment_category", period)
            m = MISSPLivingArrangement
            supplement = (
                (category == m.DOMICILIARY_CARE)
                | (category == m.PERSONAL_CARE)
                | (category == m.HOME_FOR_AGED)
                | (category == m.INSTITUTION)
            )
        elif code == "PA":
            supplement = pa_ssp.formula(person, period, parameters, federal_only=True)
        elif code == "RI":
            supplement = ri_ssp.formula(person, period, parameters, federal_only=True)
        else:
            # In CA and IA the state award calculation itself uses federal
            # SSI. If this award qualifies, the federal payment stays rounded.
            variable = ca_state_supplement_person if code == "CA" else ia_ssa_federal
            if has_input_for_period(person.simulation, variable.__name__, period):
                supplement = person(variable.__name__, period)
            else:
                federal_payment = rounded * person(
                    "takes_up_ssi_if_eligible", period.this_year
                )
                if has_input_for_period(person.simulation, "ssi", period):
                    federal_payment = person("ssi", period)
                supplement = variable.formula(
                    person, period, parameters, federal_payment
                )

        has_supplement = where(recipients, supplement > 0, has_supplement)
    return has_supplement
