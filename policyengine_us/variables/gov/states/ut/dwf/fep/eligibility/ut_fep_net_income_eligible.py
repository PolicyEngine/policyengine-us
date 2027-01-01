from policyengine_us.model_api import *


class ut_fep_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah TANF under net income test"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=212",
        # PDF pages 125-126
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
    )
    defined_for = StateCode.UT

    def formula_2008_01_01(spm_unit, period, parameters):
        # Utah net income test: countable income < 100% of SNB (strict less than)
        p = parameters(period).gov.states.ut.dwf.fep
        size = spm_unit("ut_fep_assistance_unit_size", period)
        size_capped = min_(max_(size, 1), p.payment_standard.max_unit_size)
        # Restore half cents after float32 storage. The disregard can leave a
        # half cent, which still counts when applying the strict net limit.
        income = spm_unit("ut_fep_test_2_income", period).astype(np.float64)
        countable_income = np.rint(income * 200) / 200
        return (size > 0) & (
            countable_income < p.standard_needs_budget.amount[size_capped]
        )
