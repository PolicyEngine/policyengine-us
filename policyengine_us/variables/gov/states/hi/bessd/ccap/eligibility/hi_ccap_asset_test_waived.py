from policyengine_us.model_api import *


class hi_ccap_asset_test_waived(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii CCAP emergency asset test waiver"
    definition_period = MONTH
    defined_for = StateCode.HI
    documentation = (
        "The agency waived the Hawaii asset test for this family's "
        "determination governing this month. Report only a confirmed waiver, "
        "such as emergency, essential-worker or wildfire relief. This does "
        "not waive federal eligibility or other Hawaii conditions."
    )
    # The ordinary state condition being waived, HAR 17-798.3-9(b)(2).
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19"
