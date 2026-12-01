from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.tax_unit_taxable_social_security import (
    section_86_share,
)


class tax_unit_taxable_railroad_social_security_equivalent_benefits(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Taxable Railroad Retirement social security equivalent benefits"
    documentation = (
        "Tier 1 railroad retirement benefits included in AGI: the share of "
        "tax_unit_taxable_section_86_benefits that the head's and spouse's "
        "social security equivalent benefits make up. Publication 915 "
        "Worksheet 1 gives one combined Section 86 inclusion. The model "
        "infers the split in proportion to each benefit. A reform that "
        "overrides only taxable Title II benefits leaves this share alone."
    )
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partII-sec86.htm",
        "https://www.irs.gov/pub/irs-prior/p915--2024.pdf#page=16",
    )

    def formula(tax_unit, period, parameters):
        taxable = tax_unit("tax_unit_taxable_section_86_benefits", period)
        share = section_86_share(
            tax_unit,
            period,
            "tax_unit_railroad_social_security_equivalent_benefits_for_taxability",
        )
        return taxable * share
