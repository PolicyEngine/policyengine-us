from policyengine_us.model_api import *


class vt_ccfap_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Eligible child for Vermont CCFAP"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=4",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://dcf.vermont.gov/cdd-blog/act-76-and-ccfap-updates-june-2024",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
    )

    def formula(person, period):
        # Before the waiver, only the family faces the asset test.
        return person("vt_ccfap_child_before_assets", period)

    def formula_2024_10_01(person, period):
        return person("vt_ccfap_child_before_assets", period) & person(
            "vt_ccfap_asset_eligible_child", period
        )
