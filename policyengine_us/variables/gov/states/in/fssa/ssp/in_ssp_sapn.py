from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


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
        joint_claim = person("ssi_claim_is_joint", period.this_year)
        eligible = person("in_ssp_sapn_eligible", period)
        both_eligible = (
            _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
        )
        is_couple = joint_claim & both_eligible
        budgeted = person("in_ssp_sapn_budgeted_income", period)
        pna = p.personal_needs_allowance
        individual_amount = clip(pna - budgeted, 0, p.sapn.amount.individual)
        couple_budgeted = _ssi_couple_total(person, period.this_year, budgeted)
        couple_amount = clip(2 * pna - couple_budgeted, 0, p.sapn.amount.couple)
        amount = where(is_couple, couple_amount / 2, individual_amount)
        # 405 IAC 7-1-1(c) rounds each recipient's half dollar up. Clear the
        # storage error of a couple's sum first.
        return np.floor(np.round(amount, 3) + 0.5)
