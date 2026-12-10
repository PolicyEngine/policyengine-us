from policyengine_us.model_api import *


class ny_ui_quarters_with_wages(Variable):
    """Number of calendar quarters in the standard base period in which covered-employer remuneration was paid. This is a direct input PolicyEngine cannot derive from annual data. It defaults to zero, so UI is inert in dataset runs unless supplied."""

    value_type = int
    entity = Person
    label = "New York UI quarters with remuneration"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/520",
    )
