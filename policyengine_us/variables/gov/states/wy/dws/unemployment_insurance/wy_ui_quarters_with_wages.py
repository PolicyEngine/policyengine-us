from policyengine_us.model_api import *


class wy_ui_quarters_with_wages(Variable):
    """Direct input of the number of base-period quarters with wages.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.
    """

    value_type = int
    entity = Person
    label = "Wyoming UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    reference = (
        "https://wyoleg.gov/InterimCommittee/2025/10-202510166-05DWSMemoandAttachments.pdf#page=3",
    )
