from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.individual_shared_responsibility.individual_shared_responsibility_household_income import (
    filing_unit_2014,
)


class individual_shared_responsibility_filing_threshold(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Individual shared responsibility filing threshold"
    documentation = "Section 5000A(c)(2)(B) uses the section 6012(a)(1) threshold, including age additions only."
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleD-chap48-sec5000A.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title26/html/USCODE-2018-title26-subtitleF-chap61-subchapA-partII-subpartB-sec6012.htm",
    )

    def formula_2014_01_01(tax_unit, period, parameters):
        irs = parameters(period).gov.irs
        exemption = irs.income.exemption
        amount = 0 if exemption.suspended else exemption.amount
        standard = irs.deductions.standard
        aged = tax_unit("aged_head", period).astype(int) + tax_unit(
            "aged_spouse", period
        )
        if period.start.year == 2014:
            with filing_unit_2014(tax_unit, period) as unit:
                status = unit("filing_status", period)
                count = unit("head_spouse_count", period)
            p = parameters(period).gov.aca.individual_shared_responsibility
            basic = p.basic_deduction[status]
            addition = p.age_addition[status]
        else:
            status = tax_unit("filing_status", period)
            count = tax_unit("head_spouse_count", period)
            basic = standard.amount[status]
            addition = standard.aged_or_blind.amount[status]
        threshold = amount * count + basic + aged * addition
        return where(status == status.possible_values.SEPARATE, amount, threshold)
