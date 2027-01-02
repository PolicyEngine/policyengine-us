from policyengine_us.model_api import *


class wa_cash_verified_care(Variable):
    value_type = float
    entity = Person
    label = "Verified care paid before Washington cash assistance approval"
    documentation = (
        "Report all qualifying expenses on the dependent children or "
        "incapacitated adults receiving cash aid with the worker. Include "
        "only verified payments before approval to someone other than the "
        "dependent's parent or stepparent. These amounts replace any "
        "general childcare expenses for this deduction. If two unmarried "
        "parents live with the child, also enter person_id for both and the "
        "child's parent_1_id and parent_2_id. Without these ids, or without "
        "the hours worked, the care doesn't come off, and the grants are those "
        "without an approval month."
    )
    unit = USD
    definition_period = MONTH
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
