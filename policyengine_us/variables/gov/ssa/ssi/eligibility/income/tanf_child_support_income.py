from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_child_support_income import (
    allocate_support,
)


class tanf_child_support_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = (
        "Child support attributed to beneficiaries when TANF excludes SSI recipients"
    )
    documentation = (
        "Apply each minor beneficiary's annual share to monthly receipts "
        "held by a person on SSI. Other receipts stay with the payee."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=7"
    )

    def formula(person, period, parameters):
        support = (
            person("child_support_received", period.this_year).astype(np.float64)
            / MONTHS_IN_YEAR
        )
        if not np.any(person("child_support_for_beneficiary", period.this_year)):
            return support
        ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return allocate_support(person, period, support, ssi)
