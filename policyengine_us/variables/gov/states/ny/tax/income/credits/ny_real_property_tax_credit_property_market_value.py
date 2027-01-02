from policyengine_us.model_api import *


class ny_real_property_tax_credit_property_market_value(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York real property tax credit total property market value"
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Current full market value of all distinct real properties owned by the "
        "claimant and, for a joint claim, their spouse, including residences, "
        "rental property, garages, and land. Include the full property values "
        "before ownership-share proration or debt deductions. Callers must "
        "supply this total for an audited IT-214 eligibility result; an "
        "entered total counts once and cannot fall below either claimant's "
        "reported home share. Enter zero for no property. With no total (-1), "
        "the credit adds the claimant's and joint spouse's shares, using each "
        "filer's assessment for a missing or nonpositive share. "
        "Confirm ny_real_property_tax_credit_same_home_shares to include other "
        "members' positive shares in that home. They count only if the head "
        "or joint spouse reports a positive home share, assessment or real "
        "estate taxes of their own. A positive medicaid_ltss_home_ownership_share "
        "also establishes ownership. Each person's latest share carries forward "
        "across months and years. A valid _numerator and _denominator pair "
        "replaces the decimal share in the same month, even for zero. "
        "With no explicit total, the estimate "
        "cannot fall below that owner's medicaid_ltss_home_market_value "
        "in any month with a positive share. Supply the full total for mixed properties "
        "or shares held outside the return."
    )
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (e)(7)(C)
        "https://www.tax.ny.gov/pdf/2024/inc/it214i_2024.pdf#page=1",
        "https://www.tax.ny.gov/pdf/2025/inc/it214i_2025.pdf#page=1",
    )


class ny_real_property_tax_credit_same_home_shares(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New York real property tax credit shares are in the same home"
    definition_period = YEAR
    default_value = False
    documentation = (
        "When the full property total is missing, enter true only "
        "if all primary residence shares on this return are in the claimants' "
        "home. A shared address or dependent status alone does not establish "
        "shared ownership. Other members' positive shares count only if the "
        "head or joint spouse reports a positive home share (including an "
        "LTSS ownership share), assessment or real estate taxes of their own. "
        "False excludes other members' shares."
    )
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (e)(7)(C)
        "https://www.tax.ny.gov/pdf/2024/inc/it214i_2024.pdf#page=1",
        "https://www.tax.ny.gov/pdf/2025/inc/it214i_2025.pdf#page=1",
    )
