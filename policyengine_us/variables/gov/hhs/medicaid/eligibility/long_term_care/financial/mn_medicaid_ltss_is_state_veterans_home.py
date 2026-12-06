from policyengine_us.model_api import *


class mn_medicaid_ltss_is_state_veterans_home(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Medicaid LTSS Medicaid-certified state Veterans Home resident"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Minnesota institutional Medicaid LTSS applicant resides "
        "in a Medicaid-certified state Veterans Home receiving VA per diem "
        "payments that is exempt from the 38 U.S.C. § 5503(d) $90 VA improved "
        "pension reduction, allowing deduction of the greater of the standard "
        "PNA or the resident's VA improved pension under Minn. Stat. "
        "§ 256B.0575 subd. 1(a)(1) for a single veteran or surviving spouse "
        "without a spouse or dependent child. Month-scoped (resets to False "
        "in other months)."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
        "https://uscode.house.gov/us/usc/t38/s5503/",
    )

    def formula(person, period, parameters):
        return False
