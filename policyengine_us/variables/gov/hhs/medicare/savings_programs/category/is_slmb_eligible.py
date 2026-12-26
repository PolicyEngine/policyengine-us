from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_annual_income,
    msp_annual_income_limit,
)


class is_slmb_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Specified Low-Income Medicare Beneficiary (SLMB) eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.124",
        "https://www.law.cornell.edu/cfr/text/42/435.123",
        "https://www.law.cornell.edu/cfr/text/42/406.5",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )

    def formula(person, period, parameters):
        # SLMB requires income above 100% FPL but below 120% FPL
        p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income

        # 42 CFR 435.124(b) applies the Part A test of 42 CFR 435.123(b)(1):
        # the person must be entitled to Part A. Premium-free Part A costs the
        # person nothing to hold (42 CFR 406.5(a)). Premium Part A follows
        # enrollment (42 CFR 406.20(b)), and SLMB does not pay that premium, so
        # a person below the premium-free quarters qualifies only once enrolled.
        # Every such enrollee is taken to hold premium Part A, as in
        # medicare_part_a_premium.
        part_a_entitled = person("is_premium_free_part_a", period.this_year) | person(
            "medicare_enrolled", period.this_year
        )
        # QMB, SLMB and QI are federal Medicaid benefits, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open them.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period.this_year
        )
        asset_eligible = person("msp_asset_eligible", period)

        countable_income = msp_annual_income(person, period)
        qmb_income_limit = msp_annual_income_limit(
            person, period, parameters, p.qmb.fpl_limit
        )
        slmb_income_limit = msp_annual_income_limit(
            person, period, parameters, p.slmb.fpl_limit
        )

        income_above_qmb = countable_income > qmb_income_limit
        income_below_slmb = countable_income < slmb_income_limit
        income_eligible = income_above_qmb & income_below_slmb

        return part_a_entitled & immigration_eligible & income_eligible & asset_eligible
