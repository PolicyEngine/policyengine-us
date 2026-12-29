from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income.tx_mbi_gross_earned_income import (
    current_earnings,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income.tx_mbi_mandatory_payroll_deductions import (
    current_withholding,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi._tx_mbi_fpg import (
    tx_mbi_monthly_fpg,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income._tx_mbi_infrequent_income import (
    tx_mbi_infrequent_exclusion,
)


class tx_mbi_premium(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In monthly premium quote"
    unit = USD
    definition_period = MONTH
    defined_for = "tx_mbi_eligible"
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-7100-post-eligibility-premium-budgets",
        "https://www.law.cornell.edu/cfr/text/20/416.1124",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.hhs.medicaid.mbi
        ssi = parameters(period).gov.ssa.ssi
        # M-7100, Step 1. No parental or spousal deeming, or in-kind support.
        unearned = person("ssi_unearned_income", period)
        irregular = tx_mbi_infrequent_exclusion(
            person,
            period,
            "medicaid_ltss_infrequent_or_irregular_unearned_income",
            ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap,
        )
        support = person("ssi_child_support_exclusion", period)
        set_aside = max_(person("tx_mbi_pass_unearned_income", period), 0)
        countable = (
            unearned - support - irregular - ssi.income.exclusions.general - set_aside
        )
        unearned_premium = max_(countable - ssi.amount.individual, 0)

        # Step 2 uses net earnings. Eligibility's half exclusion does
        # not apply. HHSC publishes each upper endpoint rounded up.
        wages = current_earnings(person, period)
        deductions = max_(current_withholding(person, period), 0)
        net = max_(wages - deductions, 0)
        monthly_fpg = tx_mbi_monthly_fpg(period, parameters)
        scale = p.earned_premium.copy()
        scale.thresholds = [np.ceil(rate * monthly_fpg) for rate in scale.thresholds]
        earned_premium = scale.calc(net, right=True)

        # Step 3 caps the combined charge before the disaster exemption.
        total = min_(earned_premium + unearned_premium, p.premium_cap)
        return where(person("tx_mbi_disaster_premium_exempt", period), 0, total)
