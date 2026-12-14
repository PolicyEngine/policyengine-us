from policyengine_us.model_api import *


class va_claims_eitc_or_low_income_credit(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Claims the Virginia low-income credit or EITC over the items that bar them"
    documentation = (
        "Whether the filer gives up the age deduction, the additional "
        "exemption for blind or aged taxpayers, and the National Guard, "
        "military basic pay and federal and state employee subtractions to "
        "claim the Credit for Low-Income Individuals or the Virginia Earned "
        "Income Credit. The filer does so when that lowers Virginia income tax."
    )
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-339.8/",
        # PDF pages 16, 32
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        # Va. Code 58.1-339.8(D) allows no credit under subsection B when the
        # filer, the spouse or a dependent claims any of those items. The filer
        # takes whichever gives the lower tax ("Claim the credit that benefits
        # you the most", 2026 Form 760 instructions, PDF page 32).
        simulation = tax_unit.simulation
        claiming_branch = get_override_branch(
            simulation,
            "va_claims_eitc_or_low_income_credit",
            period,
            {
                "va_claims_eitc_or_low_income_credit": np.ones(
                    (tax_unit.count,), dtype=bool
                )
            },
        )
        not_claiming_branch = get_override_branch(
            simulation,
            "va_forgoes_eitc_or_low_income_credit",
            period,
            {
                "va_claims_eitc_or_low_income_credit": np.zeros(
                    (tax_unit.count,), dtype=bool
                )
            },
        )
        tax_if_claiming = claiming_branch.calculate("va_income_tax", period)
        tax_if_not_claiming = not_claiming_branch.calculate("va_income_tax", period)
        return tax_if_claiming < tax_if_not_claiming
