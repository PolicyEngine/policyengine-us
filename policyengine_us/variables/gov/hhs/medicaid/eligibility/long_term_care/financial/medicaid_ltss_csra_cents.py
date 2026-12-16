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
        "medicaid_ltss_csra_resource_eligible evaluates cents / 100.0 in exact "
        "float64 so single-cent differences (such as $150,000.01 vs $150,000.02) "
        "are preserved for eligibility, while medicaid_ltss_csra returns the "
        "float32 USD representation stored by PolicyEngine Core. Callers "
        "should supply only one of medicaid_ltss_csra or "
        "medicaid_ltss_csra_cents for a period. In Rhode Island, "
        "medicaid_ltss_csra_resource_eligible uses one order for the initial "
        "limit and the pending-transfer cap, whether or not "
        "medicaid_ltss_csra_override is supplied: this exact-cent amount, "
        "then a nonnegative medicaid_ltss_csra_override, then a direct "
        "medicaid_ltss_csra dollar input, then the calculated allowance. "
        "Outside Rhode Island, a direct medicaid_ltss_csra dollar input, else "
        "a nonnegative medicaid_ltss_csra_override, outranks this value for "
        "both the reported allowance and resource eligibility, so the outputs "
        "agree. The reported medicaid_ltss_csra is a direct "
        "medicaid_ltss_csra input, else medicaid_ltss_csra_override, else this "
        "amount, else the calculated allowance, so in Rhode Island it can "
        "differ from the amount the resource test uses when a caller supplies "
        "more than one of these inputs. medicaid_ltss_csra_resource_eligible "
        "uses this amount only when medicaid_ltss_csra is neither reformed nor "
        "abolished and is defined for the person. "
        "In multi-person simulations where another person "
        "supplies a direct medicaid_ltss_csra input, PolicyEngine Core skips "
        "the medicaid_ltss_csra formula for the whole period, while "
        "medicaid_ltss_csra_resource_eligible isolates direct dollar overrides "
        "per person so unrelated households' medicaid_ltss_csra_cents "
        "allowances continue to govern resource eligibility. A sentinel of -1 "
        "defers to the standard medicaid_ltss_csra formula or dollar override. "
        "Defaults to -1."
    )
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm"

    def formula(person, period, parameters):
        # A formula stops a one-month exact-cent override from carrying forward.
        return -1
