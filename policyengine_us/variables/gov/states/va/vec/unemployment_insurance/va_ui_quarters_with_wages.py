from policyengine_us.model_api import *


class va_ui_quarters_with_wages(Variable):
    """Count of Virginia UI base-period quarters with insured wages.

    This is a direct input because PolicyEngine cannot derive which
    quarters have wages from annual data.
    """

    value_type = int
    entity = Person
    label = "Virginia UI quarters with wages"
    unit = "quarter"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
    )
