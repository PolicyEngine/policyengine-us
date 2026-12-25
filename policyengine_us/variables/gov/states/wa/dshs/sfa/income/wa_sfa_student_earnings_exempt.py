from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    _is_unit_caretaker,
)


class wa_sfa_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Washington State Family Assistance student earnings exemption"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://www.dshs.wa.gov/income-special-types",
    )

    def formula(person, period, parameters):
        # DSHS EA-Z Manual (Income - Special Types, item 4) extends the student
        # earnings exclusion to 19-20 year old SFA students who meet
        # WAC 388-404-0005(3): full-time participation or qualifying
        # disability education.
        year = period.this_year
        qualifying_student = person("wa_sfa_student_pathway_eligible", period) & (
            person("is_full_time_student", year) | person("is_disabled", year)
        )
        return person("wa_tanf_student_earnings_exempt", period) | (
            qualifying_student & ~_is_unit_caretaker(person, period)
        )
