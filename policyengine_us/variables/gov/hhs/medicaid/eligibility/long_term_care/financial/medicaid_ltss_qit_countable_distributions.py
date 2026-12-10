from policyengine_us.model_api import *


class medicaid_ltss_qit_countable_distributions(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable QIT / Miller Trust distributions"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly countable distributions paid out of a qualified income trust "
        "(QIT / Miller Trust) that count as income for Medicaid LTSS income "
        "eligibility in South Dakota (S.D. Admin. R. 67:46:05:33.01: amounts "
        "returned to the beneficiary) and Alaska (7 AAC 100.606(c): payments "
        "made by the trustee from the trust account to the applicant or "
        "recipient, or countable third-party payments on the individual's "
        "behalf). Report actual gross monthly QIT deposits in "
        "medicaid_ltss_unearned_income_deposited_to_qit (and/or "
        "medicaid_ltss_earned_income_deposited_to_qit) and report countable "
        "monthly distributions here; this variable is added back to monthly "
        "countable income independently of deposits, so it also captures "
        "months in which countable distributions exceed the month's deposit "
        "or occur with $0 deposited. For Arizona Income-Only Trusts under "
        "A.R.S. § 36-2934.01(D), continue using "
        "az_medicaid_ltss_income_only_trust_countable_distributions. For "
        "Iowa Medical Assistance Income Trusts (MAITs) under Iowa Code "
        "§§ 633C.1 and 633C.3 and 441 IAC 75.24(3)(b), report here (a) any "
        "countable distributions of prior trust principal (countable "
        "regardless of whether current-month income is below or above the "
        "125% MAIT ceiling) and (b) current-month deposited principal "
        "actually returned to the beneficiary by a valid below-ceiling MAIT "
        "(such as Iowa HHS Employees' Manual Title 8, Chapter I, printed "
        "p. 48's $1,754 example), while reporting current-month trust "
        "earnings separately in ia_medicaid_ltss_mait_retained_trust_earnings "
        "(retained in the trust), "
        "ia_medicaid_ltss_mait_direct_medical_earnings (paid directly to "
        "the nursing facility, other medical providers, or Medicaid; not "
        "counted as eligibility income when the MAIT is valid), or "
        "ia_medicaid_ltss_mait_current_month_distributed_earnings (paid "
        "to the beneficiary as countable income in the same month) so "
        "current-month trust earnings are also included in the 125% MAIT "
        "ceiling test without double-counting. Defaults to 0."
    )
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:33.01",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.606",
        "https://www.legis.iowa.gov/docs/iac/chapter/09-02-2026.441.75.pdf",
        "https://hhs.iowa.gov/media/18990/download#page=19",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month distribution from carrying into later months.
        return 0
