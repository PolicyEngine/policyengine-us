from policyengine_us.model_api import *


class mn_cdcc_dependent_count(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and dependent care expense credit dependent count"
    unit = "person"
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
        # Who is a qualifying person?
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1cd-26.pdf#page=3",
        "https://www.revisor.mn.gov/statutes/2024/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/statutes/cite/290.067#stat.290.067.1",
        "https://www.law.cornell.edu/uscode/text/26/21#b_1",
    )
    defined_for = "mn_cdcc_eligible"

    def formula(tax_unit, period, parameters):
        # Minn. Stat. 290.067 takes "qualifying individual" from IRC 21(b)(1):
        # through 2025 by computing the credit under IRC 21 (subd. 1(a)), and
        # from 2026 by definition (subd. 1(c)(2)). Its only change, leaving a
        # Minnesota family investment program grant out of the child's
        # support test, concerns dependency, which the model takes as an
        # input. The federal count applies IRC 21(b)(1) and 21(e)(5).
        return tax_unit("count_cdcc_eligible", period)
