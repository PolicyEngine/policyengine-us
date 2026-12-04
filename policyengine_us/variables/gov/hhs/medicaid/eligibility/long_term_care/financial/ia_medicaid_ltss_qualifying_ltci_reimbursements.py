from policyengine_us.model_api import *


class ia_medicaid_ltss_qualifying_ltci_reimbursements(Variable):
    value_type = float
    entity = Person
    label = "Iowa Medicaid LTSS qualifying long-term care insurance medical/nursing-care reimbursements"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly portion of private long-term care insurance (LTCI) benefits "
        "paid directly to a medical/nursing-care provider or strictly "
        "reimbursing covered medical/social services under 20 CFR "
        "§ 416.1103(a)(5)(i)-(ii) and Iowa HHS Employees' Manual, Title 8, "
        "Chapter E (printed p. 23 / PDF p. 26) and Chapter I (p. 27). "
        "Qualifying reimbursements are excluded from both Iowa's 300% Special "
        "Income ceiling and Iowa's 125% Medical Assistance Income Trust "
        "(MAIT) ceiling under Iowa Code ch. 633C, whereas unrestricted/retained "
        "LTCI payments (in medicaid_ltss_long_term_care_insurance_income "
        "without qualifying reimbursement status) remain countable income. "
        "A monthly formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://hhs.iowa.gov/media/4015/download#page=26",
        "https://www.legis.iowa.gov/docs/code/2026/633C.pdf",
    )

    def formula(person, period, parameters):
        return 0
