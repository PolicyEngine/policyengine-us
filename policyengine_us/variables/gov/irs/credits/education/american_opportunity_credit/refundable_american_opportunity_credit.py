from policyengine_us.model_api import *


class refundable_american_opportunity_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Refundable American Opportunity Credit"
    unit = USD
    documentation = "Value of the refundable portion of the American Opportunity Credit"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/view.xhtml?edition=prelim&num=0&req=granuleid%3AUSC-prelim-title26-section25A",
        "https://www.law.cornell.edu/uscode/text/26/25A#i",
    )

    def formula(tax_unit, period, parameters):
        aoc = parameters(period).gov.irs.credits.education.american_opportunity_credit
        refundable = aoc.refundability * tax_unit("american_opportunity_credit", period)
        # IRC 25A(i): no part of the credit is refundable for a taxpayer who
        # is a child to whom IRC 1(g) applies. amt_kiddie_tax_applies is the
        # IRC 1(g)(2) filer test (age and support tests, no joint return, a
        # living parent assumed); California's AMT already reuses it.
        child_filer = tax_unit("amt_kiddie_tax_applies", period)
        return where(child_filer, 0, refundable)
