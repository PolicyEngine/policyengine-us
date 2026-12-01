from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_assistance_school_status import (
    WACashAssistanceSchoolStatus,
)


class wa_sfa_student_pathway_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington SFA student pathway eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # WAC 388-400-0010(2)(c): SFA pathway for 19-20 year old students.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        # WAC 388-404-0005(3): student definition for the SFA pathway.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )

    def formula(person, period, parameters):
        age = person("wa_cash_assistance_age", period)
        p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
        status = person("wa_cash_assistance_school_status", period)
        status_values = WACashAssistanceSchoolStatus

        # Annual secondary or vocational enrollment proxies for the pathway
        # when monthly school information is unavailable.
        in_secondary = person("is_in_secondary_school", period.this_year)
        in_vocational = person("technical_institution_student", period.this_year)
        qualifying_student = where(
            status == status_values.UNSPECIFIED,
            in_secondary | in_vocational,
            (status == status_values.QUALIFYING_SECONDARY)
            | (status == status_values.SFA_SPECIAL_EDUCATION),
        )
        return p.age_eligible.calc(age) & qualifying_student
