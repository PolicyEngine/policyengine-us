from policyengine_us.model_api import *


class ny_ui_gross_weekly_earnings(Variable):
    """Gross remuneration paid or payable for services performed in one representative claimed week, the amount N.Y. Labor Law § 590(5)(c) reduces above the § 525 partial benefit credit and §§ 522 and 523 compare with the weekly benefit rate plus that credit. Enter pay before taxes for work done in the week (Monday to Sunday), whenever it is paid; § 517 defines remuneration as compensation for employment paid by an employer, including the money value of board and lodging. The same weekly figure is applied to every claimed week. This is a direct input PolicyEngine cannot derive from annual data. It defaults to zero, so UI is inert in dataset runs unless supplied."""

    value_type = float
    entity = Person
    label = "New York UI gross weekly earnings during a claimed week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/517",
        "https://www.nysenate.gov/legislation/laws/LAB/522",
        "https://www.nysenate.gov/legislation/laws/LAB/523",
        "https://www.nysenate.gov/legislation/laws/LAB/525",
        "https://www.nysenate.gov/legislation/laws/LAB/590",
        "https://dol.ny.gov/services/ui/partial",
    )
