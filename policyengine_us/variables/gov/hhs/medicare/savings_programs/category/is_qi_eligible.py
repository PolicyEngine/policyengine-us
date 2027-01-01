from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    facility_care_closes_qi,
    only_joint_test_gives_medicaid,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
)


class is_qi_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying Individual (QI) eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.125",
        "https://www.law.cornell.edu/cfr/text/42/435.123",
        "https://www.law.cornell.edu/cfr/text/42/406.5",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )

    def formula(person, period, parameters):
        # 42 CFR 435.125(b) applies the Part A test of 42 CFR 435.123(b)(1):
        # the person must be entitled to Part A. Premium-free Part A costs the
        # person nothing to hold (42 CFR 406.5(a)). Premium Part A follows
        # enrollment (42 CFR 406.20(b)), and QI does not pay that premium, so
        # a person below the premium-free quarters qualifies only once enrolled.
        # Every such enrollee is taken to hold premium Part A, as in
        # medicare_part_a_premium.
        part_a_entitled = person("is_premium_free_part_a", period.this_year) | person(
            "medicare_enrolled", period.this_year
        )
        # QMB, SLMB and QI are federal Medicaid benefits, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open them.
        immigration_eligible = federal_medicaid_immigration_status_eligible(
            person, period, parameters
        )
        asset_eligible = person("msp_asset_eligible", period)

        # At 120% of poverty the federal QI band begins (42 CFR 435.124(b)
        # and 435.125(b)). A higher state QMB limit or an inclusive SLMB
        # limit can still cover that income and take priority over QI.
        qmb, slmb, qi = msp_tier_limits(person, period, parameters)
        income_eligible = qi & ~qmb & ~slmb

        # QI excludes those eligible for other Medicaid coverage
        medicaid_eligible = facility_care_closes_qi(person, period) | (
            person("is_medicaid_eligible", period.this_year)
            & ~person("pa_spouse_without_medicaid_as_couple", period)
            & ~only_joint_test_gives_medicaid(person, period, parameters)
        )

        return (
            part_a_entitled
            & immigration_eligible
            & income_eligible
            & asset_eligible
            & ~medicaid_eligible
        )
