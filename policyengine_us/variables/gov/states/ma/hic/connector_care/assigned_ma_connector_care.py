from policyengine_us.model_api import *


class assigned_ma_connector_care(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Massachusetts ConnectorCare"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        # PDF pages 3-4, 8, 11: 956 CMR 12.03 (Enrollee, Enrollment and
        # Premium Assistance), 12.10(2) and 12.12(10).
        "https://www.mass.gov/doc/956-cmr-12-eligibility-enrollment-and-hearing-process-for-connector-programs/download#page=3",
    )
    documentation = (
        "The ConnectorCare premium subsidy for a tax unit that takes up "
        "Marketplace coverage, and zero otherwise. The Health Connector pays "
        "carriers on behalf of ConnectorCare enrollees (956 CMR 12.12(10)), "
        "and an eligible individual must choose a health plan in order to be "
        "enrolled (956 CMR 12.10(2)), even when the plan has no premium. "
        "Take-up is effective_takes_up_aca, as in assigned_aca_ptc."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("ma_connector_care", period) * tax_unit(
            "effective_takes_up_aca", period
        )
