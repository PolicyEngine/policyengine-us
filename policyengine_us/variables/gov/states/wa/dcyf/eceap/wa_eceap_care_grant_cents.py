from policyengine_us.model_api import *


class wa_eceap_care_grant_cents(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Annual applicable Washington ECEAP care grant in cents"
    documentation = (
        "Total applicable foster care grant, countable kinship payments, or "
        "adoption support in the verified income period, stored in cents for "
        "the application month. Enter zero if there is no applicable payment."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2024-25-ECEAP-Performance-Standards.pdf#page=50",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandardstrainingcopy.pdf#page=48",
    )
