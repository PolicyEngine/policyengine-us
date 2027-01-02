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


def il_tanf_receives_ssi(person, period, hidden=None):
    """Whether this person gets SSI this month, by entry or calculation.

    hidden is what other people's entries hide from the calculated payment.
    """
    paid = person("ssi", period) > 0
    entered = reported(person, "ssi", period)
    if has_input_for_period(person.simulation, "ssi", period):
        # One entered amount stores zero for everybody who enters none.
        calculated = person("takes_up_ssi_if_eligible", period.this_year) & (
            person("ssi_if_takes_up", period) > 0
        )
        paid = where(entered, paid, calculated)
    # The calculated payment can itself overlook income or savings.
    if hidden is None:
        hidden = person("il_tanf_hidden_ssi_reduction", period)
    left = np.round(person("ssi_if_takes_up", period) - hidden, 2) > 0
    paid = paid & (entered | (hidden <= 0) | left)
    return paid | person("receives_ssi", period)
