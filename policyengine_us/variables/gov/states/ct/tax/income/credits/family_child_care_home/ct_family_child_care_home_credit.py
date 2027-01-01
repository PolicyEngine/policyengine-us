from policyengine_us.model_api import *


class ct_family_child_care_home_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut licensed family child care home credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/2026/sup/chap_229.htm#sec_12-704j",
        "https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040-instructions_1226.pdf#page=4",  # Line 20e
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ct.tax.income.credits.family_child_care_home
        homes = tax_unit("ct_licensed_family_child_care_homes", period)
        return homes * p.amount
