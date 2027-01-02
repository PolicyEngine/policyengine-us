from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse.ssi_spousal_deeming_child_allocations import (
    ssi_spousal_child_allocation_total,
)


class ms_wd_ineligible_child_allocations(Variable):
    value_type = float
    entity = Person
    label = "Mississippi Working Disabled ineligible child allocations"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=48",
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=49",
    )

    def formula(person, period, parameters):
        allocation = ssi_spousal_child_allocation_total(
            person,
            period,
            person("ssi_ineligible_child_allocation_monthly", period),
            include_siblings=False,
        )
        # Chapter 400.06 applies these allocations only to a spouse's income.
        return where(person.marital_unit.nb_persons() > 1, allocation, 0)
