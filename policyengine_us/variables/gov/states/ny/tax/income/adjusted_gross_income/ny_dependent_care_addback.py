from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import credit_exclusion


class ny_dependent_care_addback(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York dependent care assistance addition"
    unit = USD
    definition_period = YEAR
    end = "2021-12-31"
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/607",  # (a)
        "https://uscode.house.gov/us/usc/t26/s129/#a-2",
        "https://www.tax.ny.gov/pdf/2021/inc/it558i_2021.pdf#page=3",  # A-022
    )

    def formula_2021(tax_unit, period, parameters):
        # IT-558 A-022 reverses only the temporary section 129(a)(2)(D)
        # increase. Section 129(a)(2)(C) still governs marital status.
        exclusion = credit_exclusion(tax_unit, period, parameters)
        caps = parameters(
            period.last_year
        ).gov.irs.gross_income.dependent_care_assistance_programs.reduction_amount
        cap = where(
            tax_unit("cdcc_treated_as_unmarried", period),
            caps["SINGLE"],
            caps[tax_unit("filing_status", period)],
        )
        return max_(0, exclusion - cap)
