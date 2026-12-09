from policyengine_us.model_api import *


class ri_property_tax_dependent_taxable_railroad_pension_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit taxable railroad pension benefits of tax unit dependents"
    unit = USD
    documentation = (
        "The taxable part of railroad retirement benefits other than tier 1 "
        "that a tax unit's dependents receive. It is on the dependent's own "
        "return, outside the claimant's federal adjusted gross income, and "
        "R.I. Gen. Laws 44-33-3 counts the gross amount of any pension or "
        "annuity received by all persons of a household. The tax-free part "
        "counts through tax_exempt_railroad_pension_benefits. Each "
        "dependent's net repayment is floored at zero."
    )
    definition_period = YEAR
    reference = (
        # 44-33-3(6) and (7): "the gross amount of any pension or annuity
        # (including Railroad Retirement Act benefits ...)".
        "http://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm",
        # Part 5: "all income received by you and all other persons living in
        # your household"; line 20 takes pensions and annuities at their
        # gross amounts.
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=2",
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        pension = person("taxable_railroad_pension_benefits", period)
        return tax_unit.sum(dependent * max_(pension, 0))
