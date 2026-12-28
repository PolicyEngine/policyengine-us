from policyengine_us.model_api import *


class fl_ui_gross_weekly_earnings(Variable):
    """Gross earnings during a week of unemployment (§ 443.111(4)(b)).
    PolicyEngine cannot derive weekly earnings during an unemployment spell
    from annual data, so this is a direct input. The amount is weekly even
    though the definition period is annual. Defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Florida UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.FL
    reference = "https://www.flsenate.gov/Laws/Statutes/2026/443.111"
