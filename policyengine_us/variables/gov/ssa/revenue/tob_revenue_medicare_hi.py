from policyengine_us.model_api import *
from policyengine_us.tools.tob import income_tax_with_social_security_override
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.ira.ira_219g_taxable_social_security import (
    section_86_magi_without_ira_deduction,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.tax_unit_taxable_social_security import (
    section_86_share,
)
from policyengine_us.variables.gov.ssa.revenue.tax_unit_taxable_social_security_pre_1993 import (
    taxable_section_86_pre_1993,
)


class tob_revenue_medicare_hi(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Medicare HI trust fund revenue from SS benefit taxation"
    documentation = (
        "Tax revenue credited to Medicare HI under section 121(e)(1)(B), as "
        "amended by OBRA 1993 section 13215(c). HI receives the increase in "
        "chapter 1 income tax liability after nonrefundable credits and "
        "before refundable credits attributable to the 1993 amendments: "
        "total taxation-of-"
        "benefits revenue less the pre-1993 OASDI allocation. Both amounts "
        "exclude chapter 2A net investment income tax under section 1411 and "
        "use branches to calculate signed marginal chapter 1 liabilities, "
        "retaining negative unit differences for aggregation. The OASDI "
        "allocation caps old-law inclusion at actual inclusion, so HI gets "
        "nothing from a unit whose inclusion does not exceed the pre-1993 "
        "amount. Section 121(e)(3)(C) gives social security benefits the "
        "section 86(d)(1) meaning, so section 121(e)(1)(B) also credits HI "
        "with the 1993 amendments' increase on the social security "
        "equivalent part of tier 1 railroad retirement benefits. "
        "The railroad comparison caps its pre-1993 inclusion at actual "
        "inclusion, just as the Title II comparison does."
    )
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/401",
        "https://www.law.cornell.edu/uscode/text/26/1411",
        "https://www.ssa.gov/OP_Home/comp2/F098-021.html",
        "https://www.law.cornell.edu/uscode/text/26/86#d_1",
    )

    def formula(tax_unit, period, parameters):
        total = tax_unit("tob_revenue_total", period)
        oasdi = tax_unit("tob_revenue_oasdi", period)
        title_ii_increase = total - oasdi
        railroad_variable = (
            "tax_unit_taxable_railroad_social_security_equivalent_benefits"
        )
        actual_railroad = tax_unit(railroad_variable, period)
        if not actual_railroad.any():
            return title_ii_increase

        pre_1993 = taxable_section_86_pre_1993(tax_unit, period, parameters)
        railroad_share = section_86_share(
            tax_unit,
            period,
            "tax_unit_railroad_social_security_equivalent_benefits_for_taxability",
        )
        old_railroad = min_(actual_railroad, pre_1993 * railroad_share)
        if np.array_equal(old_railroad, actual_railroad):
            return title_ii_increase

        old_title_ii = min_(
            tax_unit("tax_unit_taxable_social_security_pre_1993", period),
            tax_unit("tax_unit_taxable_social_security", period),
        )
        # The existing comparison holds the current railroad inclusion fixed.
        # Hold Title II at its old-law amount for the railroad comparison.
        title_ii_old_law_tax = tax_unit(
            "income_tax_with_pre_1993_social_security", period
        )
        # Pub. 590-A Appendix B figures taxable benefits before the IRA
        # deduction. Use that worksheet's income with the old section 86
        # limit when the railroad comparison changes inclusion.
        current_inclusion_for_ira = tax_unit("ira_219g_taxable_social_security", period)
        pre_1993_inclusion_for_ira = taxable_section_86_pre_1993(
            tax_unit,
            period,
            parameters,
            modified_agi=section_86_magi_without_ira_deduction(
                tax_unit, period, parameters
            ),
        )
        inclusion_for_ira = where(
            old_railroad < actual_railroad,
            min_(current_inclusion_for_ira, pre_1993_inclusion_for_ira),
            current_inclusion_for_ira,
        )
        both_old_law_tax = income_tax_with_social_security_override(
            tax_unit.simulation,
            period,
            taxable_social_security=old_title_ii,
            taxable_railroad=old_railroad,
            section_86_inclusion_for_ira=inclusion_for_ira,
        )
        return title_ii_increase + (title_ii_old_law_tax - both_old_law_tax)
