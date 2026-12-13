from policyengine_us.model_api import *


class ri_property_tax_railroad_pension_benefits_outside_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit taxable railroad pension benefits outside federal AGI"
    unit = USD
    documentation = (
        "The taxable part of railroad retirement benefits other than tier 1 "
        "that the claimant's federal adjusted gross income leaves out. A tax "
        "unit dependent's is on the dependent's own return, and R.I. Gen. "
        "Laws 44-33-3 counts the gross amount of any pension or annuity "
        "received by all persons of a household. The head's and spouse's "
        "counts here only when a reform takes it out of federal gross income. "
        "The tax-free part counts through tax_exempt_railroad_pension_benefits. "
        "Each person's net repayment is floored at zero."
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
        source = "taxable_railroad_pension_benefits"
        pension = max_(person(source, period), 0)
        if source not in parameters(period).gov.irs.gross_income.sources:
            return tax_unit.sum(pension)
        return tax_unit.sum(person("is_tax_unit_dependent", period) * pension)
