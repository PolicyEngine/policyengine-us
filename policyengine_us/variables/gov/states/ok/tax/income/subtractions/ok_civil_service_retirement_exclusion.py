from policyengine_us.model_api import *


class ok_civil_service_retirement_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Oklahoma federal civil service retirement in lieu of Social Security exclusion"
    )
    unit = USD
    definition_period = YEAR
    documentation = (
        "Despite the subtractions folder, this feeds Oklahoma's adjustments to "
        "Oklahoma adjusted gross income (ok_adjustments), not its subtractions "
        "from federal adjusted gross income."
    )
    reference = (
        # 68 O.S. § 2358(E)(18)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        # Schedule 511-A, line A3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=15",
    )
    defined_for = StateCode.OK
    adds = ["ok_civil_service_retirement_exclusion_person"]
