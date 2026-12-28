from policyengine_us.model_api import *


class oh_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the ORC 4141.01(R)(1) tests: enough qualifying
    weeks in the base period, a high enough average weekly wage in them and,
    with an earlier benefit year, enough covered work and pay since that year
    began (oh_ui_meets_requalifying_test). A claimant who fails any of them
    gets no benefits.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Ohio Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.01"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance.eligibility
        weeks = person("oh_ui_qualifying_weeks", period)
        aww = person("oh_ui_average_weekly_wage", period)
        # ORC 4141.01(R)(1) sets the minimum at this share, with no rounding.
        min_aww = p.statewide_average_weekly_wage * p.min_average_weekly_wage_share
        # ORC 4141.01(R)(1): work and pay since an earlier benefit year began.
        meets_requalifying_test = person("oh_ui_meets_requalifying_test", period)
        return (
            (weeks >= p.min_qualifying_weeks)
            & (aww >= min_aww)
            & meets_requalifying_test
        )
