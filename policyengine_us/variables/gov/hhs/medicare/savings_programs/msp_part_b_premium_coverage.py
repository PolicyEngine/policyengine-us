from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.eligibility.has_aged_or_disabled_medicaid_besides_msp import (
    facility_care_closes_qi,
    only_joint_test_gives_medicaid,
    other_medicaid_buy_in,
    resident_waits_for_buy_in,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouses_separate_this_month,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def covered_premium(
    person, period, parameters, excludes_qi=False, care_excludes_qi=False
):
    """Standard premium of the months in which a savings program pays it.

    ``excludes_qi`` marks people whose other Medicaid closes the QI group.
    Medicaid that pays for facility care closes it where ``care_excludes_qi`` is
    true, and elsewhere until the state's payment for all Medicaid groups starts.
    """
    enrolled = person("medicare_enrolled", period)
    monthly_standard_premium = person("base_part_b_premium", period) / MONTHS_IN_YEAR
    # MSP coverage is a federal Medicaid benefit, so the federal Medicaid
    # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
    # applies. State-funded Medicaid coverage does not open it.
    monthly_coverage = 0
    spouse = _ssi_spouse_index(person, period)
    paid_before = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        immigration_eligible = federal_medicaid_immigration_status_eligible(
            person, month, parameters
        )
        asset_eligible = person("msp_asset_eligible", month)
        qmb, slmb, _ = msp_tier_limits(person, month, parameters)
        in_qi_band = ~qmb & ~slmb
        qi_is_closed = excludes_qi & ~person(
            "pa_spouse_without_medicaid_as_couple", month
        )
        if np.any(qi_is_closed):
            qi_is_closed = qi_is_closed & ~only_joint_test_gives_medicaid(
                person, month, parameters
            )
        qi_is_closed = qi_is_closed | (
            facility_care_closes_qi(person, month)
            & (care_excludes_qi | resident_waits_for_buy_in(person, month, parameters))
        )
        eligible_for_coverage = (
            enrolled
            & person("msp_income_eligible", month)
            & asset_eligible
            & immigration_eligible
            & ~(qi_is_closed & in_qi_band)
        )
        # QMB starts the month after the decision (42 U.S.C. 1396a(e)(8)).
        decided_now = qmb & msp_spouses_separate_this_month(person, month, spouse)
        eligible_for_coverage &= paid_before | ~decided_now
        paid_before = eligible_for_coverage
        monthly_coverage += where(eligible_for_coverage, monthly_standard_premium, 0)
    return monthly_coverage


class msp_part_b_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part B premium amount covered by MSP"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.70",
    )
    documentation = """
    Annual standard Part B premium amount paid on the enrollee's behalf through a
    Medicare Savings Program. Other aged or disabled Medicaid excludes QI,
    as does Medicaid that pays for the person's care in a facility, but both leave
    QMB and SLMB intact, each at the state's own income limit.
    Retain QI-band premium coverage for Illinois pending clarification of
    SMIB coverage, for residents whose care Medicaid doesn't pay.

    Medicaid payment for nursing home care closes QI in Illinois too, whose
    SMIB program lists no group that fits these residents. States that pay
    Part B for all Medicaid groups also pay it for them, so there the coverage
    stays up to the QI limit, except in the months before that payment starts
    (42 CFR 407.47(d)(1)). medicaid_part_b_buy_in_premium_coverage holds
    what such a state pays at any income.

    If a move to a facility brings a spouse into QMB, its payment starts in the
    next month, unless a savings program paid already (42 U.S.C. 1396a(e)(8)).
    msp_category names the group from the month of the decision.

    The coverage amount is capped at the standard Part B premium. Any IRMAA amount
    above the standard premium remains the enrollee's responsibility.
    """

    def formula(person, period, parameters):
        # The list of states that pay for all Medicaid groups starts in 2024.
        # In earlier years facility care closes QI only outside those states.
        state = person.household("state_code_str", period)
        buy_in = parameters("2024-01-01").gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        return covered_premium(person, period, parameters, care_excludes_qi=~all_groups)

    def formula_2024_01_01(person, period, parameters):
        state = person.household("state_code_str", period)
        income = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
        buy_in = parameters(period).gov.hhs.medicare.part_b.buy_in
        all_groups = buy_in.covers_all_medicaid_groups[state].astype(bool)
        _, excludes_qi = other_medicaid_buy_in(person, period, all_groups)
        excludes_qi = excludes_qi & ~income.state_limit_covers_qi_band[state].astype(
            bool
        )
        return covered_premium(
            person, period, parameters, excludes_qi, care_excludes_qi=~all_groups
        )
