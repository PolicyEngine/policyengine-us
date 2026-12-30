from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._iowa_family import (
    iowa_family_members,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)


class ia_medicaid_worker_family_size(Variable):
    entity = Person
    value_type = int
    definition_period = MONTH
    label = "Family size for Iowa Medicaid for Employed People with Disabilities"
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://hhs.iowa.gov/media/4012/download#page=120",
    )

    def formula(person, period, parameters):
        spouse = medicaid_established_spouse_indices(person, period.this_year)
        size = np.zeros(person.count, dtype=int)
        for _, included in iowa_family_members(person, period, parameters, spouse):
            size += included
        return size
