from policyengine_us.model_api import *


class section_22_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Section 22 income"
    unit = USD
    documentation = "Income upon which the elderly or disabled credit is applied"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/22#c",
        "https://www.law.cornell.edu/uscode/text/26/22#e_1",
        # 2026 Instructions for Schedule R, lines 13a and 13b.
        "https://www.irs.gov/pub/irs-pdf/i1040sr.pdf#page=4",
    )

    def formula(tax_unit, period, parameters):
        elderly_disabled = parameters(period).gov.irs.credits.elderly_or_disabled
        # Calculate initial amount
        filing_status = tax_unit("filing_status", period)
        person = tax_unit.members
        # Section 22 looks only at the taxpayer and, on a joint return, the
        # spouse: 22(c)(2)(A) counts the spouses who are qualified
        # individuals, 22(c)(2)(B) uses their disability income, and
        # 22(c)(3)(A) the amounts "received by the individual (or, in the
        # case of a joint return, by either spouse)". A dependent's age,
        # disability income and benefits do not enter.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        num_qualifying_individuals = tax_unit.sum(
            person("qualifies_for_elderly_or_disabled_credit", period)
            & head_or_spouse
        )
        separate = filing_status == filing_status.possible_values.SEPARATE
        # Section 22(c)(2)(A)(iii) sets a separate filer's initial amount,
        # so the separate-return condition comes first: select takes the
        # first true condition.
        initial_amount = select(
            [
                separate & (num_qualifying_individuals >= 1),
                num_qualifying_individuals == 1,
                num_qualifying_individuals == 2,
            ],
            [
                elderly_disabled.amount.separate,
                elderly_disabled.amount.one_qualified,
                elderly_disabled.amount.two_qualified,
            ],
            default=0,
        )

        # Limitations on under-65s

        is_elderly = person("age", period) >= elderly_disabled.age
        num_elderly = tax_unit.sum(is_elderly & head_or_spouse)
        disability_income = person("total_disability_payments", period)
        non_elderly_disability_income = tax_unit.sum(
            disability_income * ~is_elderly * head_or_spouse
        )

        cap = (
            num_elderly * elderly_disabled.amount.one_qualified
            + non_elderly_disability_income
        )

        capped_amount = min_(initial_amount, cap)
        # Section 22(c)(3)(A) reduces the amount by nontaxable pensions,
        # annuities and disability benefits payable under title II of the
        # Social Security Act, the Railroad Retirement Act or a law the
        # Department of Veterans Affairs administers, or excluded "under any
        # provision of law not contained in this title". The tax-free part of
        # an employer pension or annuity (tax_exempt_pension_income) is a
        # return of the employee's cost, excluded by section 72 of this
        # title, so it is not a reduction. Schedule R, line 13b: "Don't
        # include amounts that are treated as a return of your cost of a
        # pension or annuity."
        # The head's and spouse's benefits, the same total whose taxable
        # part section 86 sets.
        total_social_security = tax_unit(
            "tax_unit_social_security_for_taxability", period
        )
        taxable_social_security = tax_unit("tax_unit_taxable_social_security", period)
        non_taxable_social_security = total_social_security - taxable_social_security
        capped_reduced_amount = capped_amount - non_taxable_social_security
        agi = tax_unit("adjusted_gross_income", period)

        amount_over_phase_out = max_(
            0, agi - elderly_disabled.phase_out.threshold[filing_status]
        )
        phase_out_reduction = elderly_disabled.phase_out.rate * amount_over_phase_out

        amount = max_(0, capped_reduced_amount - phase_out_reduction)
        # Section 22(e)(1): a married individual filing a separate return
        # takes the credit only if the spouses lived apart for the whole
        # year. Schedule R gives a separate filer only boxes 8 and 9, both
        # conditioned on "you lived apart from your spouse for all of" the
        # year, so a separate filer who lived with the spouse has no line 19
        # section 22 amount. The bar sits here, not on the credit, so that
        # readers of the line 19 amount, such as Michigan's subtraction,
        # see it too.
        lived_together = tax_unit("cohabitating_spouses", period)
        return where(separate & lived_together, 0, amount)
