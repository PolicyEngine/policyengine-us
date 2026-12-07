from policyengine_us.model_api import *


class pell_grant_head_income_tax_paid(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Pell Grant head income tax paid"
    documentation = (
        "Federal income tax paid by a dependent student's parents, or by an "
        "independent student and spouse, as reported on Form 1040 line 24 "
        "(Formula A line 4 and Formulas B and C line 4 of the Student Aid "
        "Index formula)."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#c_1_A",
        "https://fsapartners.ed.gov/sites/default/files/2026-2027/2026-2027_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2026-2027_application-and-verification-guide_ch2-filling-out-fafsa-form.pdf#page=27",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances
        # Form 1040 line 24 cannot be negative.
        return max_(
            0, tax_unit_non_dep_add(tax_unit, period, p.income_tax_paid_sources)
        )
