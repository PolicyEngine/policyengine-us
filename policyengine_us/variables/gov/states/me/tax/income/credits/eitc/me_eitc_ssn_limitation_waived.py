from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_filing_requirement_met


class me_eitc_ssn_limitation_waived(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Maine waives the EITC's Social Security number limitation"
    documentation = (
        "From 2021, 36 M.R.S. 5219-S(7) waives IRC 32(m) for a federal filer. "
        "Use a supplied filing status for the year. Otherwise include those "
        "required to file, filing voluntarily or willing to file for a "
        "refundable credit, including Maine's own."
    )
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-S.html",
        "https://www.law.cornell.edu/uscode/text/26/32#m",
    )
    defined_for = StateCode.ME

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.me.tax.income.credits.eitc
        # Section 5219-S(7) requires a federal return. A calculated
        # tax_unit_is_filer accounts only for federal credits and misses
        # a return filed to claim Maine's refundable credit. Infer filing
        # in that case, before the age expansion changes voluntary filing.
        return p.itin_eligible & eitc_filing_requirement_met(
            tax_unit, period, use_filing_input=True
        )
