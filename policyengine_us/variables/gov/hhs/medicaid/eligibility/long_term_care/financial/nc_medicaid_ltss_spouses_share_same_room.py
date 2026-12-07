from policyengine_us.model_api import *


class nc_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "North Carolina dual-institutionalized spouses share the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a North Carolina marital unit are "
        "institutionalized, share the same room in a facility, and both "
        "request Medicaid to pay for cost of care under NC DHHS MA-2270 "
        "Section V.A.3. Couple budgeting ($317 MNIL, $3,000 reserve, $140 "
        "combined PNA) applies in that case and fails closed as UNMODELED; "
        "spouses in separate rooms or separate facilities, or where only one "
        "spouse requests Medicaid, use individual budgeting per MA-2270 "
        "Section V.A.2. A monthly formula resets this flag to False in "
        "unspecified months."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf"

    def formula(marital_unit, period, parameters):
        return False
