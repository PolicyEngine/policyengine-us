from policyengine_us.model_api import *


class medicaid_ltss_csra_cents(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS exact-cent direct CSRA override"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional exact-cent integer override for a direct Community Spouse "
        "Resource Allowance (CSRA) award (e.g., 15_000_002 for $150,000.02, "
        "including court-ordered or fair-hearing CSRA awards above PolicyEngine "
        "Core's $131,072 float32 cent-precision ceiling). When non-negative, "
        "this value overrides medicaid_ltss_csra with exact float64 cent "
        "precision (cents / 100.0) in both medicaid_ltss_csra and "
        "medicaid_ltss_csra_resource_eligible. A sentinel of -1 defers to the "
        "standard medicaid_ltss_csra formula or dollar override. Defaults to -1."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2"

    def formula(person, period, parameters):
        # A formula stops a one-month exact-cent override from carrying forward.
        return -1
