from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class il_tanf_payment_eligible_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible requirements for Illinois Temporary Assistance for Needy Families (TANF) payment"
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.10",
        "https://www.dhs.state.il.us/page.aspx?item=13251",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        immigration_status_eligible = person(
            "il_tanf_immigration_status_eligible_person", period
        )
        return ~il_tanf_receives_ssi(person, period) & immigration_status_eligible


def il_tanf_receives_ssi(person, period):
    """Whether this person gets SSI this month, by entry or calculation."""
    paid = person("ssi", period) > 0
    if has_input_for_period(person.simulation, "ssi", period):
        # One entered amount stores zero for everybody who enters none.
        # The calculated payment can itself overlook an unentered total.
        payment = person("ssi_if_takes_up", period) - person(
            "il_tanf_hidden_ssi_countable_income", period
        )
        calculated = person("takes_up_ssi_if_eligible", period.this_year) & (
            np.round(payment, 2) > 0
        )
        paid = where(reported(person, "ssi", period), paid, calculated)
    return paid | person("receives_ssi", period)


def il_tanf_ssi_hidden_by_entry(person, period, receives_ssi=None):
    """Whether another person's SSI entry hides this person's calculated SSI."""
    if receives_ssi is None:
        receives_ssi = il_tanf_receives_ssi(person, period)
    shown = (person("ssi", period) > 0) | person("receives_ssi", period)
    return receives_ssi & ~shown
