from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
)
from policyengine_us.variables.gov.ssa.ssi.ssi_couple_computation_applies import (
    ssi_facility_separates_spouses,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income_without_loss_offset import (
    ssi_countable_income_without_loss_offset,
)


class in_ssp_sapn(Variable):
    value_type = float
    entity = Person
    label = "Indiana Supplemental Assistance for Personal Needs"
    unit = USD
    definition_period = MONTH
    defined_for = "in_ssp_sapn_eligible"
    reference = (
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf",
        "https://secure.ssa.gov/poms.nsf/lnx/0501401001CHI",
        # PDF pages 12-13, 35
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=12",
        "https://www.ssa.gov/OP_Home/ssact/title19/1924.htm#act-1924-b",
    )

    def formula(person, period, parameters):
        # Medicaid PM 5000 § 5005.05.00: SAPN = PNA minus budgeted
        # income (IC 12-15-32-6.5, 405 IAC 7-1-1(c)).
        # The budget adds actual federal SSI to countable income after
        # applying the state's self-employment and community-spouse rules.
        p = parameters(period).gov.states["in"].fssa.ssp
        joint_claim = person("ssi_claim_is_joint", period.this_year)
        eligible = person("in_ssp_sapn_eligible", period)
        both_eligible = (
            _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
        )
        is_couple = joint_claim & both_eligible
        ssi_monthly = person("ssi", period)
        business_sources = parameters(period).gov.ssa.ssi.income.sources.self_employment
        # Section 1924(b)(1) keeps the community spouse's income outside
        # this resident's Medicaid post-eligibility budget.
        separate_spouse = eligible & ssi_facility_separates_spouses(person, period)
        year = period.this_year
        raw_earned = ssi_earned_income_before_nese_deduction(person, year, parameters)
        countable_income = ssi_countable_income_without_loss_offset(
            person,
            period,
            parameters,
            business_sources,
            state=StateCode.IN,
            earnings_adjustment=raw_earned - person("ssi_earned_income", year),
            separate_spouse=separate_spouse,
        )
        max_individual = p.sapn.amount.individual
        max_couple = p.sapn.amount.couple
        pna = p.personal_needs_allowance

        individual_amount = max_(
            min_(pna - ssi_monthly - countable_income, max_individual),
            0,
        )
        couple_budgeted = _ssi_couple_total(
            person, period.this_year, ssi_monthly + countable_income
        )
        couple_amount = max_(
            min_(2 * pna - couple_budgeted, max_couple),
            0,
        )
        return where(is_couple, couple_amount / 2, individual_amount)
