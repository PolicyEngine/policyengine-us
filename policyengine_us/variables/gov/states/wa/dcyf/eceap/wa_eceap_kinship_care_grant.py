from policyengine_us.model_api import *


class wa_eceap_kinship_care_grant(Variable):
    value_type = float
    entity = Person
    label = "Washington ECEAP applicable kinship care grant"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "Total DSHS Non-Needy Relative, in loco parentis, legal guardian, and "
        "tribal payments applicable to the child in kinship care. Report "
        "the child's SSI and Social Security under their own income variables."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
    )
