from policyengine_us.model_api import *


class ok_ptc_homestead_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma property tax credit real estate taxes paid on the homestead"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Real estate taxes paid on the homestead, Form 538-H line 15. The "
        "credit covers only the ad valorem taxes on the home the claimant "
        "occupies, not taxes on other real estate or personal property. "
        "Defaults to all of the tax unit's real estate taxes; set it when "
        "some of those taxes are on other property."
    )
    reference = (
        # 68 O.S. 2904(5)-(6): "property taxes" are the ad valorem taxes on
        # the household, the living quarters occupied by the owner.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93066",
        # 2026 Form 538-H, line 15 and the definition of property taxes.
        # PDF pages 2-3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/538-H.pdf#page=2",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        return add(tax_unit, period, ["real_estate_taxes"])
