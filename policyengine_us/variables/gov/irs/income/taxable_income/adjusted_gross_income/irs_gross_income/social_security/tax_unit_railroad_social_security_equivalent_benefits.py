from policyengine_us.model_api import *


class tax_unit_railroad_social_security_equivalent_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit Railroad Retirement social security equivalent benefits"
    unit = USD
    documentation = (
        "The members' net social security equivalent benefits, reported in "
        "Form RRB-1099 box 5. The amount can be negative when repayments "
        "exceed the year's benefits."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86#d_1_B",
        # Pub. 915 (2024), "Repayments More Than Gross Benefits", PDF page 15.
        "https://www.irs.gov/pub/irs-prior/p915--2024.pdf#page=15",
    )

    def formula(tax_unit, period, parameters):
        benefits = tax_unit.members(
            "railroad_social_security_equivalent_benefits", period
        )
        if np.any(~np.isfinite(benefits)):
            raise ValueError(
                "railroad_social_security_equivalent_benefits must be finite"
            )
        return tax_unit.sum(benefits)
