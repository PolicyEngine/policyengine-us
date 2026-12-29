from policyengine_us.model_api import *


class va_low_income_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Virginia Low Income Tax Credit"
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-339.8/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-760-instructions.pdf#page=30",
    )

    def formula(tax_unit, period, parameters):
        # This eligibility covers every credit under Va. Code 58.1-339.8(B):
        # the low-income credit (B 1) and the non-refundable (B 2) and
        # refundable (B 3) EITC. The filer can give up the barred items to
        # claim a credit (va_claims_eitc_or_low_income_credit).
        # Criteria 1: Not qualified to claim EITC if anyone in the tax unit claimed any of the following:
        p = parameters(period).gov.states.va.tax.income.credits.eitc.low_income_tax
        program_eligible = add(tax_unit, period, p.ineligible_programs) == 0

        # Criteria 2: Not qualified if a filer is claimed as a dependent on
        # another taxpayer's return. Neither Va. Code 58.1-339.8 nor the
        # instructions settle a joint return where only one spouse is
        # claimed. We read the statute's bar on the credit "against such tax
        # of a dependent" as reaching a joint return, which carries both
        # spouses' tax, so either spouse being claimed bars it.
        filer_is_dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere", period
        )

        # Criteria 3: Va. Code 58.1-339.8(D)(4) also bars the credit when
        # "any person claimed as a dependent" claims the additional exemption
        # for blind or aged taxpayers on their own return; the exemption
        # belongs to that taxpayer (58.1-322.03(2)(b)), so it is never on this
        # return. The model has no Virginia return for a dependent. A blind or
        # aged dependent is taken to claim the exemption unless the tax unit
        # claims the credits: a dependent with no income claims nothing, and
        # one who files can forgo it as the head and spouse forgo theirs
        # (va_claims_eitc_or_low_income_credit).
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        aged_or_blind = person("is_irs_aged", period) | person("is_blind", period)
        claims_credit = tax_unit("va_claims_eitc_or_low_income_credit", period)
        dependent_claims_exemption = (
            tax_unit.any(dependent & aged_or_blind) & ~claims_credit
        )

        return (
            program_eligible
            & ~filer_is_dependent_elsewhere
            & ~dependent_claims_exemption
        )
