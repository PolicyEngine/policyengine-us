from policyengine_us.model_api import *


class ks_cdcc_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas child and dependent care expenses credit before the tax limit"
    unit = USD
    definition_period = YEAR
    reference = (
        # K.S.A. 79-32,111c(a)
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0111c.html",
        "https://www.ksrevenue.gov/pdf/ip21.pdf",
        "https://www.ksrevenue.gov/pdf/ip22.pdf",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.credits
        # Kansas matches the federal credit taken
        return p.cdcc_fraction * tax_unit("cdcc", period)
