from policyengine_us.model_api import *


class pell_grant_return_filed_in_whole_dollars(Variable):
    entity = TaxUnit
    value_type = bool
    definition_period = YEAR
    default_value = False
    label = "Pell Grant tax return was filed in whole dollars"
    documentation = (
        "Enter true for each award year from 2024-25 when using the second "
        "preceding tax year and the filers rounded all return lines to dollars. "
        "For example, on the 2022 return round wages and interest separately, "
        "each Schedule 1 adjustment separately and each proprietor's Schedule SE "
        "before deducting half the tax. The same applies to 2023 for 2025-26. "
        "False or blank keeps the existing calculation, including cents, except "
        "that a total left blank beside another person's or return's entered "
        "total is calculated and doesn't count as zero. "
        "The SAI worksheet has its own rounding rule. For complex returns enter "
        "filed wages and business income, adjusted_gross_income, taxable_income "
        "and each proprietor's self_employment_tax for the tax year, or supply "
        "the entire line 24 tax as pell_grant_head_income_tax_paid for the award year."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/i1040gi--2022.pdf#page=23",
        "https://www.irs.gov/pub/irs-prior/i1040tt--2022.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/f1040sse--2022.pdf",
        "https://uscode.house.gov/us/usc/t20/s1087vv/#a",
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        # A previous return's election says nothing about this return.
        return False
