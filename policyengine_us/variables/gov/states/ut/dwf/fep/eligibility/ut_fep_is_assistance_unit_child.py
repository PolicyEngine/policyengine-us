from policyengine_us.model_api import *


class ut_fep_is_assistance_unit_child(Variable):
    value_type = bool
    entity = Person
    label = "Child in the Utah Family Employment Program assistance unit"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200"
    defined_for = StateCode.UT
    documentation = (
        "The model uses the SPM unit and assumes members under 18 are "
        "unemancipated children unless specified otherwise. For an 18-year-old, "
        "report true only for an unemancipated child with no high school diploma "
        "or equivalent, in qualifying full-time secondary school or equivalent "
        "training, with verified expected completion before age 19."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        return person("age", period.this_year) < p.eligibility.child_age_limit
