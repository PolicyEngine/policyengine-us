from policyengine_us.model_api import *


class pa_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Child and Dependent Care Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # Pennsylvania Fiscal Code section 1603-W(a) and (c)(2)
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?act=176&chpt=16W&iFrame=true&sessInd=0&smthLwInd=0&txtType=HTM&yr=1929",
        # "taxpayers must receive the federal credit to also be eligible for
        # the state credit in Pennsylvania"
        "https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/personal-income-tax/child-and-dependent-care-credit",
        # Schedule DC for 2022, the first year: the same test, and the 30% rate
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2022/2022_pa-40dc.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/f2441--2022.pdf#page=1",
        # Credit Limit Worksheet, line 3
        "https://www.irs.gov/pub/irs-prior/i2441--2022.pdf#page=6",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        # The credit is for residents "who receive a credit under section 21 of
        # the Internal Revenue Code" (Schedule DC instructions). A filer whose
        # federal tax limit is zero receives none: the Form 2441 instructions
        # say "if zero or less, stop; you can't take the credit".
        receives_federal_credit = tax_unit("cdcc", period) > 0
        # The amount uses the 2022 federal rates before the federal tax
        # liability limit, as on 2022 Form 2441 line 9a. So a filer whose
        # federal credit is cut, but not to zero, gets the full state amount.
        uncapped_credit = tax_unit("pre_obbba_cdcc_potential", period)
        p = parameters(period).gov.states.pa.tax.income.credits.cdcc
        return receives_federal_credit * p.match * uncapped_credit
