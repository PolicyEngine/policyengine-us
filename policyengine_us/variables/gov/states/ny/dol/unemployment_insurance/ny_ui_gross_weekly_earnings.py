from policyengine_us.model_api import *


class ny_ui_gross_weekly_earnings(Variable):
    """Gross remuneration paid or payable for services in one representative claimed week under N.Y. Labor Law §§ 522-525 and 590(5)(c). The same weekly figure is applied to every claimed week. This is a direct input PolicyEngine cannot derive from annual data. It defaults to zero, so UI is inert in dataset runs unless supplied."""

    value_type = float
    entity = Person
    label = "New York UI gross weekly earnings during a claimed week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/520",
    )
