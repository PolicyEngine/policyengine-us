from policyengine_us.model_api import *


class tax_exempt_railroad_social_security_equivalent_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax-exempt Railroad Retirement social security equivalent benefits"
    unit = USD
    documentation = (
        "The head's and spouse's tier 1 railroad retirement benefits that "
        "section 86 leaves out of AGI. Net railroad repayments offset "
        "Title II benefits up to the amount received on the same return."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/86#d_1_B"

    def formula(tax_unit, period, parameters):
        railroad = tax_unit(
            "tax_unit_railroad_social_security_equivalent_benefits_for_taxability",
            period,
        )
        title_ii = tax_unit("tax_unit_social_security_for_taxability", period)
        taxable = tax_unit(
            "tax_unit_taxable_railroad_social_security_equivalent_benefits", period
        )
        return max_(railroad, -title_ii) - taxable
