from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


def ssi_self_employment_net(person, period, sources):
    """Combined signed net profit from the business sources in SSI earnings."""
    business_sources = [
        name for name in sources.self_employment if name in sources.earned
    ]
    return add(person, period, business_sources) if business_sources else 0


def ssi_nese_deduction_rate(period, parameters):
    """The share of positive net profit that section 411(a)(11) deducts."""
    p = parameters(period).gov
    rate = getattr(p.ssa.ssi.income, "historical_nese_deduction_rate", None)
    if rate is None:
        tax = p.irs.self_employment.rate
        rate = p.irs.ald.misc.employer_share * (tax.social_security + tax.medicare)
    return rate


def ssi_nese_deduction(person, period, parameters):
    """The statutory deduction from positive net self-employment profit."""
    rate = ssi_nese_deduction_rate(period, parameters)
    if rate == 0:
        return 0
    sources = parameters(period).gov.ssa.ssi.income.sources
    return max_(ssi_self_employment_net(person, period, sources), 0) * rate


def ssi_earned_income_before_nese_deduction(person, period, parameters):
    """SSI's signed income base before its deduction, preserving supplied inputs."""
    earned = person("ssi_earned_income", period)
    if annual_input(person, period, "ssi_earned_income") is not None:
        return earned
    return earned + ssi_nese_deduction(person, period, parameters)


class ssi_earned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI earned income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0500820102",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVI-partA-sec1382a.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapII-sec411.htm",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500820210",
    )
    documentation = (
        "Earned income for SSI, excluding health insurance premiums paid "
        "through pretax payroll salary reductions under a qualified "
        "cafeteria plan. The disjoint after-tax premium inputs do not "
        "reduce SSI wages. Positive combined net business profits receive "
        "the statutory employer-equivalent deduction."
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.income.sources.earned
        if not sources:
            return 0
        # Title XVI imports the section 411(a)(11) deduction for net earnings.
        # Section 411(b)'s tax floor defines self-employment income separately.
        earned_income = add(person, period, sources) - ssi_nese_deduction(
            person, period, parameters
        )
        if "employment_income" not in sources:
            return earned_income
        # POMS SI 00820.102C.2 excludes salary-reduction premiums from
        # wages; C.4 counts ordinary payroll deductions. Limit the exclusion
        # to wages so it cannot reduce self-employment income.
        wages = max_(person("employment_income", period), 0)
        pretax_premiums = max_(person("pre_tax_health_insurance_premiums", period), 0)
        return earned_income - min_(wages, pretax_premiums)
