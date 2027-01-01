from policyengine_us.model_api import *


class federal_scholarship_tax_credit_credit_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal Scholarship Tax Credit tax-liability limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25F/",
        "https://uscode.house.gov/us/usc/t26/s26/",
        "https://uscode.house.gov/us/usc/t26/s24/",
    )

    def formula_2027_01_01(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits.federal_scholarship
        preceding_credits = (
            add(tax_unit, period, p.preceding_credits) if p.preceding_credits else 0
        )
        liability = tax_unit("income_tax_before_credits", period)
        sole_filer = tax_unit.nb_persons() == 1
        own_tax = tax_unit.members("dependent_income_tax_before_credits", period)
        liability = liability + where(sole_filer, tax_unit.sum(own_tax), 0)
        preceding_ctc = tax_unit("ctc_reserved_for_scholarship_credit", period)
        # A lone filer classified as a dependent cannot claim themselves.
        sole_dependent = sole_filer & tax_unit.any(
            tax_unit.members("is_tax_unit_dependent", period)
        )
        preceding_ctc = where(sole_dependent, 0, preceding_ctc)
        return max_(liability - preceding_credits - preceding_ctc, 0)
