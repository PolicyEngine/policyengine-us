from policyengine_us.model_api import *


class pa_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Child and Dependent Care Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # Pennsylvania Fiscal Code section 1603-W(c)(2)
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?act=176&chpt=16W&iFrame=true&sessInd=0&smthLwInd=0&txtType=HTM&yr=1929",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2022/2022_pa-40dc.pdf",
        "https://www.irs.gov/pub/irs-prior/f2441--2022.pdf#page=1",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        # Pennsylvania uses the 2022 federal rates before the federal tax
        # liability limit, as on 2022 Form 2441 line 9a.
        cdcc = tax_unit("pre_obbba_cdcc_potential", period)
        p = parameters(period).gov.states.pa.tax.income.credits.cdcc
        return p.match * cdcc
