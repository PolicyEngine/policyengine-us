from policyengine_us.model_api import *


class vt_section_1202_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont section 1202 gain addition"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = "https://legislature.vermont.gov/statutes/section/32/151/05811"

    def formula_2026(tax_unit, period, parameters):
        # 32 V.S.A. 5811(21)(A)(v) adds this gain to Vermont income from 2026.
        return tax_unit("vt_federally_excluded_section_1202_gain", period)
