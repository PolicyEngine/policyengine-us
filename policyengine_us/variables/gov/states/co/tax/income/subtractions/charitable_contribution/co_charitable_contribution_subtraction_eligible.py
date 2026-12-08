from policyengine_us.model_api import *


class co_charitable_contribution_subtraction_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Colorado charitable contribution subtraction"
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104AD_2022.pdf#page=1",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=12",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1+CCR+201-2&ruleVersionId=11214#page=15",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1%20CCR%20201-2&ruleVersionId=12424#page=23",
        # 1 CCR 201-2, Rule 39-22-104(4)(m)(1)
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        # Rule (1)(a) excludes filers claimable as dependents, even if
        # they qualify for a limited federal standard deduction.
        dependent_elsewhere = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        # Rule (1)(b) excludes separate filers whose spouse itemizes.
        filing_status = tax_unit("filing_status", period)
        spouse_itemizes = (filing_status == filing_status.possible_values.SEPARATE) & (
            tax_unit("separate_filer_itemizes", period)
        )
        return (
            ~tax_unit("tax_unit_itemizes", period)
            & ~dependent_elsewhere
            & ~spouse_itemizes
        )
