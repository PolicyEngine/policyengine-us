from policyengine_us.model_api import *


class co_state_supplement_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Colorado State Supplement Eligible"
    definition_period = MONTH
    defined_for = StateCode.CO
    # PDF pages 91-92
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=91"

    def formula(person, period, parameters):
        # 9 CCR 2503-5 3.546 and 3.547(A), (D): AND-CS is for clients
        # "receiving SSI due to a disability or blindness". 3.548(A)
        # calculates grants "on an individual basis with just one client per
        # case", so each member of an SSI couple qualifies on their own.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        is_disabled = person("is_ssi_disabled", period.this_year)
        is_blind = person("is_blind", period.this_year)
        disabled_or_blind = is_disabled | is_blind
        age = person("age", period.this_year)
        p = parameters(period).gov.states.co.ssa.state_supplement
        in_age_range = p.age_range.calc(age)
        # 9 CCR 2503-5 3.520.61(B) excludes inmates from Adult Financial.
        incarcerated = person("is_incarcerated", period)
        # 3.548(D), (F): a resident of a hospital or nursing home can get only a
        # personal needs allowance of at most $79, which isn't modeled, not the
        # grant that would fill the standard above SSI's $30. The grant stays
        # "until the month following the first full calendar month" there. Without
        # an entry for the month before, a month counts as the first one.
        # An approved temporary stay keeps SSI's community rate, and the grant.
        # NOTE: adult residents still get the grant.
        arrangement = person("ssi_federal_living_arrangement", period)
        child_in_facility = (
            (arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY)
            & person("ssi_lives_in_medical_treatment_facility", period.last_month)
            & (
                person("is_child", period.this_year)
                | (person("age_in_month", period) < 18)
            )
        )
        return (
            disabled_or_blind
            & receives_ssi
            & in_age_range
            & ~incarcerated
            & ~child_in_facility
        )
