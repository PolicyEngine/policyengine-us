from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
    net_qbi,
)


class sstb_qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "SSTB qualified business income"
    documentation = (
        "Qualified business income from a specified service trade or business "
        "(SSTB) under IRC §199A(d)(2). Tracked separately from non-SSTB QBI so "
        "the §199A(d)(3) applicable-percentage phaseout above the threshold can "
        "reduce only the SSTB component."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec199A.htm",
        "https://www.ecfr.gov/current/title-26/section-1.199A-3#p-1.199A-3(b)(1)(vi)",
    )

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters, sstb=True)
