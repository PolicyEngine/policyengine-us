from policyengine_us.model_api import *


class id_ui_forecasted_unemployment_rate(Variable):
    documentation = """
    Official forecasted, seasonally adjusted Idaho unemployment rate
    applicable to the claimed benefit weeks.

    This is a direct input because PolicyEngine cannot derive it from annual
    household data and has no source for the official forecasted series. It
    defaults to zero, which selects the "2.9% or Lower" column of the Idaho
    Code § 72-1367(3) table: a 20-week maximum, matching the department's
    March 2026 UI facts sheet.
    """

    value_type = float
    entity = Person
    label = "Idaho official forecasted unemployment rate"
    unit = "/1"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
        "https://www.labor.idaho.gov/wp-content/uploads/2026/07/UI-facts.pdf#page=1",
    )
