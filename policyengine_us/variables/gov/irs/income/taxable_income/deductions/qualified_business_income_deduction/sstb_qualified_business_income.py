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
        "https://www.law.cornell.edu/uscode/text/26/199A#c",
        "https://www.law.cornell.edu/uscode/text/26/199A#d_2",
    )

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters, sstb=True)


class passive_sstb_qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "Effect of passive income on SSTB qualified business income"
    documentation = (
        "How much passive income changes sstb_qualified_business_income. Passive "
        "income takes a share of the business deductions, so less is subtracted "
        "from specified service income. The section 199A(i) minimum deduction "
        "counts only active income, so it leaves this effect out."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/199A#i"

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters, sstb=True, passive_part=True)
