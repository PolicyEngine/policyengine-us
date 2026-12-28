from policyengine_us.model_api import *


def eaedc_input_entered(person, period, name):
    """Distinguish a supplied false or zero from Core's fill for another person."""
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return person.filled_array(False)
    # The YAML builder stores the original sparse entries separately.
    situation = simulation.situation_input or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    # Array inputs without a sparse situation supply every person's value.
    if not people or not any(name in facts for facts in people.values()):
        return person.filled_array(True)

    def entered(facts):
        value = facts.get(name)
        if isinstance(value, dict):
            periods = (
                to_period(str(key))
                for key, amount in value.items()
                if amount is not None
            )
            return any(p.start <= period.start <= p.stop for p in periods)
        return value is not None

    if len(people) == person.count:
        return np.array([entered(people[pid]) for pid in person.ids])
    # Each point on a simulation axis repeats the original people in order.
    return np.tile(
        [entered(facts) for facts in people.values()], person.count // len(people)
    )


def individual_applicants(person, period):
    caregiver = person("ma_eaedc_caregiver_applicant", period)
    elderly = person("ma_eaedc_elderly_applicant", period)
    # A modeled elderly category alone keeps the original unit and grant.
    individual = eaedc_input_entered(
        person, period, "ma_eaedc_ssi_application_pending_or_denied"
    ) | eaedc_input_entered(person, period, "ma_eaedc_earnings_disregard_month")
    return where(person.spm_unit.any(caregiver), caregiver, elderly & individual)


class ma_eaedc_individual_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Designated Massachusetts EAEDC caregiver or elderly applicant with eligible immigration status"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=53"

    def formula(person, period, parameters):
        status = person("immigration_status", period.this_year)
        return individual_applicants(person, period) & (
            status != status.possible_values.UNDOCUMENTED
        )
