from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start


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
        def meets_minimum(tree):
            eligibility = tree.gov.states.oh.odjfs.unemployment_insurance.eligibility
            wage = eligibility.statewide_average_weekly_wage
            return aww >= wage * p.min_average_weekly_wage_share

        wage_eligible = read_at_claim_start(
            person, period, parameters, "2024-12-29", meets_minimum
        )
        # ORC 4141.01(R)(1): work and pay since an earlier benefit year began.
        meets_requalifying_test = person("oh_ui_meets_requalifying_test", period)
        return (
            (weeks >= p.min_qualifying_weeks) & wage_eligible & meets_requalifying_test
        )
