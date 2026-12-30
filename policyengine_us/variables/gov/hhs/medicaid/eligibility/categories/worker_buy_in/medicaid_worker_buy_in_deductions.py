from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    spouse_info,
    spouse_value,
)


class medicaid_worker_buy_in_deductions(Variable):
    entity = Person
    value_type = float
    label = "Additional state-authorized Medicaid worker deductions"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Allowable deductions after ordinary SSI adjustments. Do not include "
        "work expenses or other amounts already deducted in the budget. "
        "In Maryland the default includes qualifying employer insurance "
        "payments by either spouse. A reported total for the applicant "
        "replaces that default and should already include those payments."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.41/index.full.html",
    )

    def formula(person, period, parameters):
        maryland = person.household("state_code", period.this_year) == StateCode.MD
        if not maryland.any():
            return 0
        # COMAR 10.09.41.04A and B(2)(b) use both co-resident spouses'
        # payments, even when only one person is applying for EID.
        spouse, _ = spouse_info(person, period.this_year)
        paid = max_(person("medicaid_worker_buy_in_health_premiums", period), 0)
        return where(maryland, paid + spouse_value(paid, spouse), 0)
