from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income.tx_mbi_gross_earned_income import (
    current_earnings,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi.income.tx_mbi_countable_earned_income import (
    tx_mbi_disability,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.mbi._tx_mbi_fpg import (
    tx_mbi_monthly_fpg,
)


class tx_mbi_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Texas Medicaid Buy-In eligibility before premium payment"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-101",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-105",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-107",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-109",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-113",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-115",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-5200-medicaid-buy-income-limits",
        "https://www.hhs.texas.gov/services/health/medicaid-chip/medicaid-chip-programs-services/programs-children-adults-disabilities/medicaid-buy-adults",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.hhs.medicaid.mbi
        ssi = parameters(period).gov.ssa.ssi
        # Texas applies the disability requirement at every age and
        # disregards substantial gainful activity under 1 TAC § 360.107.
        disability = tx_mbi_disability(person, period)
        working = current_earnings(person, period) > 0
        # Each applicant has a separate budget, including a minor at home.
        # Report each person's share of joint assets in that person's inputs.
        resources = person("ssi_countable_resources", period.this_year)
        exempt = max_(person("tx_mbi_exempt_resources", period), 0)
        limit = ssi.eligibility.resources.limit.individual + p.resource_exclusion
        # 1 TAC 360.111 and the approved plan use countable earnings.
        # HHSC's public overview describes a gross ceiling.
        countable = person("tx_mbi_countable_earned_income", period)
        income_limit = np.ceil(tx_mbi_monthly_fpg(period, parameters) * p.income_limit)
        return (
            disability
            & working
            & (resources - exempt <= limit)
            & (countable < income_limit)
            & ~person("is_in_medicaid_facility", period)
            & person("is_medicaid_immigration_status_eligible", period.this_year)
        )
