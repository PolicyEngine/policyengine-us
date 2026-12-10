from policyengine_us.model_api import *


class pa_ui_full_time_weekly_wage(Variable):
    """Direct input for full-time weekly wage, computed to the nearest dollar under 34 Pa. Code § 65.115; for example, weekly salary goes here while wages paid during the base year go in the base-period inputs. PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Pennsylvania UI is inert
    in dataset runs unless claim inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI full time weekly wage"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
    )
