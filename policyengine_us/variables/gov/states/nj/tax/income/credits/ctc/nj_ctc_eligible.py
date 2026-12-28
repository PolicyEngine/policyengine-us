from policyengine_us.model_api import *


class nj_ctc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the New Jersey child tax credit"
    definition_period = YEAR
    reference = (
        "https://pub.njleg.state.nj.us/Bills/2022/PL22/24_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/26_.HTM",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=44",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2022/1040i.pdf#page=44",
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=46",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:4-17.1(d) requires married taxpayers to file jointly
        # unless they file federally as head of household or surviving spouse.
        # Each exception has its own filing status, so only SEPARATE fails.
        filing_status = tax_unit("filing_status", period)
        return filing_status != filing_status.possible_values.SEPARATE
