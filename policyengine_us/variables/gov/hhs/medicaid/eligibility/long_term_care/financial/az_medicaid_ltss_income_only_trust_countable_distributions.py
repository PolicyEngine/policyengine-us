from policyengine_us.model_api import *


class az_medicaid_ltss_income_only_trust_countable_distributions(Variable):
    value_type = float
    entity = Person
    label = "Arizona Medicaid LTSS countable Income-Only Trust distributions"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly disbursements from an Arizona ALTCS Income-Only Trust "
        "(42 USC 1396p(d)(4)(B); A.R.S. § 36-2934.01(D)) paid directly to "
        "the beneficiary (including personal needs allowance disbursements "
        "issued to the beneficiary) or paid to a third party on the "
        "beneficiary's behalf for food or shelter. Under A.R.S. "
        "§ 36-2934.01(D) (statute-first; overriding AHCCCS EPM MA803E's "
        "manual exclusion of third-party food payments—see "
        "us-az:medicaid-ltss-trust-third-party-food-payments), "
        "share-of-cost payments made directly to the nursing facility are "
        "excluded, while direct beneficiary payments and third-party "
        "payments for food or shelter are added back to countable monthly "
        "income for the 300% ALTCS income test. Callers must only report "
        "trust deposits for a trust that satisfies A.R.S. § 36-2934.01(E) "
        "(combined countable nontrust income and income assigned to the "
        "trust does not exceed the State Plan private-pay rate). Defaults "
        "to zero."
    )
    reference = (
        "https://www.azleg.gov/ars/36/02934-01.htm",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_800_Trusts/803_Special_Treatment_Trusts/E_Special_Treatment_Trusts_and_ALTCS_Eligibility.htm",
        "https://epm.azahcccs.gov/epmplus/Examples/E803_Special_Treatment_Trust_Examples/A_STTs_and_Income_Calculations.htm",
    )

    def formula(person, period, parameters):
        # Reset monthly so one-time trust distributions never carry into later months.
        return 0
