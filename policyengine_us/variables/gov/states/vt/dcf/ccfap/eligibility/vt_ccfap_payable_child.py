from policyengine_us.model_api import *


class vt_ccfap_payable_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Meets Vermont CCFAP child and asset tests for payment"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
    )

    def formula(person, period):
        # When one child has a supplied determination, Core fills omitted
        # determinations with False. Recover the ordinary child test for them.
        # A positive determination still needs this child's own asset test.
        determined = person("vt_ccfap_eligible_child", period)
        ordinary = person("vt_ccfap_child_before_assets", period)
        return (determined | ordinary) & person("vt_ccfap_asset_eligible_child", period)
