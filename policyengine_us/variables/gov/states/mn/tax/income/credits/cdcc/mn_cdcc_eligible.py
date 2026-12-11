from policyengine_us.model_api import *


class mn_cdcc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Minnesota child and dependent care expense credit"
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
        # Married Persons Filing Separately
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cd-25.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1cd-26.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1cd-26.pdf#page=3",
        "https://www.revisor.mn.gov/statutes/2024/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/statutes/cite/290.067#stat.290.067.7",
        "https://www.law.cornell.edu/uscode/text/26/21#e_2",
        "https://www.law.cornell.edu/uscode/text/26/21#e_4",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cdcc
        if p.separate_filers_excluded:
            # IRC 21(e)(2): a married filer must file jointly, unless IRC
            # 21(e)(4) treats a separate filer living apart from the spouse
            # as unmarried. Minn. Stat. 290.067 applied IRC 21 through 2025
            # (subd. 1(a)) and applies IRC 21(e) from 2026 (subd. 7).
            return tax_unit("cdcc_filing_status_eligible", period)
        return True
