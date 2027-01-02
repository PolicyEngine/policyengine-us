from policyengine_us.model_api import *


class hi_tanf_child_support_transferred(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Child support transferred to Hawaii DHS for TANF"
    defined_for = StateCode.HI
    # HAR 17-676-32(b)-(e)
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf"
    documentation = (
        "Part of child_support_received paid directly to the department or "
        "turned over after the first authorization month. Leave out support "
        "kept by the family and amounts already omitted from reported income."
    )

    def formula(person, period, parameters):
        # A transfer in a previous month does not establish a later one.
        return 0
