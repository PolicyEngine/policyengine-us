from policyengine_us.model_api import *


class pa_ui_gross_weekly_earnings(Variable):
    """Direct input for gross remuneration paid or payable for services in one representative claimed week under 43 P.S. §§ 753(u) and 804(d); for example, enter $31 here, not in base-period wages, for a claimed week with $31 of work earnings. PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Pennsylvania UI is inert
    in dataset runs unless claim inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
    )
