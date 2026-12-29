from policyengine_us.model_api import *


class or_tanf_citizenship_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Oregon TANF citizenship requirement"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-120-0110",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-120-0125",
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        # The annual flag misses the midyear addition in OAR 461-120-0125(1)(m).
        status = person("immigration_status", period.this_year)
        cofa = status.possible_values.COFA_RESIDENT
        qualified = parameters(period).gov.dhs.immigration.qualified_noncitizen_status
        return (
            person("is_citizen_or_legal_immigrant", period.this_year)
            | person("or_tanf_citizenship_exception", period)
            | ((status == cofa) & (cofa.name in qualified))
        )
