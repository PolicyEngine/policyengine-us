from policyengine_us.model_api import *


class md_medicaid_ltss_d2f_medical_expenses(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = (
        "Maryland Medicaid LTSS COMAR 10.09.24.10D(2)(f) allowable medical deductions"
    )
    documentation = (
        "Monthly incurred medical expenses allowable as direct deductions from "
        "total income when determining available income for Maryland "
        "institutional Medicaid current eligibility under COMAR "
        "10.09.24.10D(2)(f)-(g) BEFORE testing available income against "
        "projected cost of care under COMAR 10.09.24.10D(6): (i) Medicare and "
        "other health insurance premiums, deductibles, or coinsurance charges "
        "not subject to third-party payment; and (ii) necessary medical care or "
        "remedial services recognized under State law but not subject to "
        "Medical Assistance reimbursement (incurred within 3 months before "
        "application, capped at MA reimbursement fees where applicable, "
        "excluding transfer-penalty NF bills). Supply State-Plan-covered "
        "spend-down bills allowable only under COMAR 10.09.24.10D(8)(e)(iii) "
        "via medicaid_ltss_medically_needy_expenses. A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10"
    default_value = 0

    def formula(person, period, parameters):
        return 0
