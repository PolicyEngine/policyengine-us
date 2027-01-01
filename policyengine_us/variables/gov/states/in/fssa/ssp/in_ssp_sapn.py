from policyengine_us.model_api import *


class in_ssp_sapn(Variable):
    value_type = float
    entity = Person
    label = "Indiana Supplemental Assistance for Personal Needs"
    unit = USD
    definition_period = MONTH
    defined_for = "in_ssp_sapn_eligible"
    reference = (
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf#page=2",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-7-1-1",
        "https://secure.ssa.gov/poms.nsf/lnx/0501401001CHI",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ssp
        # 405 IAC 7-1-1(b) takes the recipient's own SSI and income off the
        # allowance, so each spouse in a facility has a separate budget.
        budgeted = person("in_ssp_sapn_budgeted_income", period)
        remainder = p.personal_needs_allowance - budgeted
        # 405 IAC 7-1-1(c) rounds to whole dollars, half dollars up.
        return np.floor(clip(remainder, 0, p.sapn.amount.individual) + 0.5)
