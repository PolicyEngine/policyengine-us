from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class nd_ltcg_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "North Dakota long-term capital gains subtraction from federal taxable income"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.tax.nd.gov/sites/www/files/documents/forms/individual/2021-iit/form-nd-1-2021.pdf#page=1",  # line 7
        "https://www.tax.nd.gov/sites/www/files/documents/forms/individual/2021-iit/individual-income-tax-booklet-2021.pdf#page=14",
        "https://www.tax.nd.gov/sites/www/files/documents/forms/individual/2022-iit/form-nd-1-2022.pdf#page=1",  # line 7
        "https://www.tax.nd.gov/sites/www/files/documents/forms/individual/2022-iit/2022-individual-income-tax-booklet.pdf#page=14",
        # PDF pages 14-15
        "https://www.tax.nd.gov/sites/www/files/documents/forms/individual/2025-iit/2025-individual-income-tax-booklet.pdf#page=14",
        "https://ndlegis.gov/cencode/t57c38.pdf#nameddest=57-38-30p3",  # 2(d)(1)
    )
    defined_for = StateCode.ND

    def formula(tax_unit, period, parameters):
        # N.D.C.C. 57-38-30.3(2)(d)(1) reduces the individual's federal taxable
        # income by 40% of "the taxpayer's net long-term capital gain"; the
        # Form ND-1 line 6 worksheet takes it from the filer's Schedule D. A tax
        # unit dependent's gains are on the dependent's own return.
        # Worksheet line 1 is Schedule D line 15, the net long-term gain with
        # capital gain distributions, which are long-term (26 U.S.C.
        # 852(b)(3)(B)) and go on line 3 when there is no Schedule D. Line 2 is
        # Schedule D line 16, which adds the net short-term gain or loss. If
        # either is zero or less, no exclusion is allowed.
        lines = filer_schedule_d_lines(tax_unit, period)
        net_ltcg = max_(0, min_(lines.line_15, lines.line_16))
        p = parameters(period).gov.states.nd.tax.income
        return net_ltcg * p.taxable_income.subtractions.ltcg_fraction
