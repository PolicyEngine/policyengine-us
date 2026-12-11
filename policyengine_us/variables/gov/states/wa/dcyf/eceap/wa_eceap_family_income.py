from policyengine_us.model_api import *


class wa_eceap_family_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington ECEAP family income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Calendar-year income of the family applying for Washington ECEAP. "
        "The family may have lived in another state in its income year."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
    )
    adds = "gov.states.wa.dcyf.eceap.income_sources"
