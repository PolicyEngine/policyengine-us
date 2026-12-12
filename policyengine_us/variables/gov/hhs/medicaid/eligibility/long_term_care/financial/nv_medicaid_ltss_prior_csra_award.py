from policyengine_us.model_api import *


class nv_medicaid_ltss_prior_csra_award(Variable):
    value_type = float
    entity = Person
    label = "Nevada prior CSRA award locked at assessment or application"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Prior Community Spouse Resource Allowance (CSRA) established at "
        "initial assessment or application for a continuing Nevada "
        "institutional Medicaid LTSS beneficiary under NV MAM F-115.2.2 "
        "(e.g., $157,920 established in 2025). When non-negative on a "
        "continuing determination, Nevada preserves the previously locked "
        "award rather than repricing it to the current calendar year's "
        "indexed maximum. A sentinel of -1 computes the current-year "
        "statutory CSRA. Defaults to -1."
    )
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/mam/f-100-long-term-care-services-ada-8.2025.pdf#page=6"

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return -1
