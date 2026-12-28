from policyengine_us.model_api import *


class co_charitable_contribution_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado charitable contribution subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=394",
        # PDF pages 23-24
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1%20CCR%20201-2&ruleVersionId=12424#page=23",
        # PDF pages 165-167
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=165",
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104AD_2022.pdf#page=1",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=12",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1+CCR+201-2&ruleVersionId=11214#page=15",
        # 1 CCR 201-2, Rule 39-22-104(4)(m)(1)
    )
    defined_for = "co_charitable_contribution_subtraction_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.co.tax.income.subtractions.charitable_contribution
        # Apply the adjustment to the claimable section 170 deduction under
        # C.R.S. 39-22-104(4)(m)(I) and Rule 39-22-104(4)(m)(1).
        return max_(tax_unit("charitable_deduction", period) - p.adjustment, 0)
