from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.ira.ira_219g_magi import (
    ira_219g_magi_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
)


class roth_ira_magi(Variable):
    value_type = float
    entity = Person
    label = "Modified adjusted gross income for Roth IRA contributions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/408A#c_3_B_i",
        # A-5.
        "https://www.law.cornell.edu/cfr/text/26/1.408A-3",
    )

    def formula_2026(person, period, parameters):
        # 26 U.S.C. 408A(c)(3)(B)(i) and 26 CFR 1.408A-3, A-5: the modified
        # AGI of section 219(g)(3)(A), without income from a conversion to a
        # Roth IRA. It disregards the IRA deduction, so taxable Social
        # Security is figured before that deduction.
        # Candidate: us:roth-ira-magi-social-security
        tax_unit = person.tax_unit
        conversions = tax_unit_non_dep_sum("taxable_roth_conversions", tax_unit, period)
        # Leave conversions out of the sum. Taking them off the stored total
        # would lose cents in its 32-bit rounding.
        filer_magi = where(
            conversions == 0,
            tax_unit("ira_219g_magi", period),
            ira_219g_magi_amount(
                tax_unit, period, parameters, ["taxable_roth_conversions"]
            ),
        )

        dependent = person("is_tax_unit_dependent", period)
        if not np.any(dependent):
            return filer_magi
        income, deductions = dependent_income_and_deductions(person, period, parameters)
        # Form 1040 line 1e is part of the dependent's own income.
        income += max_(0, person("taxable_dependent_care_benefits", period))
        before_ss = income - add(
            person,
            period,
            [d for d in deductions if d != "dependent_traditional_ira_deduction"],
        )
        dependent_ss = dependent_taxable_social_security_amount(
            person,
            period,
            parameters,
            before_ss + person("tax_exempt_interest_income", period),
        )
        dependent_magi = (
            before_ss + dependent_ss - person("taxable_roth_conversions", period)
        )
        return where(dependent, dependent_magi, filer_magi)
