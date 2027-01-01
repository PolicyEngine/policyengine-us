from policyengine_us.model_api import *


class files_return_for_aca_ptc(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Files a federal return that claims the ACA premium tax credit"
    documentation = """
    Whether the tax unit files a federal income tax return on which it can
    claim the premium tax credit. A joint return reported as filed solely to
    recover withholding or estimated tax cannot claim the credit. Otherwise,
    a filer qualifies, as does a tax unit that takes up a credit it is
    due: it either receives advance payments, after which it "must file an
    income tax return for that taxable year ... and reconcile the advance
    credit payments" (26 CFR 1.6011-8(a)), or claims the credit on Form 8962
    with its return. Taking up coverage when the credit is $0 gives no such
    reason to file. A tax unit that neither files nor takes up a credit gets
    none, which keeps aca_ptc to filers as IRS filing data count it.
    """
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#a",
        "https://www.law.cornell.edu/cfr/text/26/1.6011-8#a",
        # Chart C, item 5: a return is required if advance payments of the
        # premium tax credit were made.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        refund_only = joint & tax_unit("aca_joint_return_refund_only", period)
        files = tax_unit("tax_unit_is_filer", period)
        ab = getattr(parameters(period).gov, "abolitions", None)
        if ab is not None and "aca_ptc" in ab and bool(ab["aca_ptc"]):
            return files & ~refund_only
        takes_up = tax_unit("effective_takes_up_aca", period)
        credit = tax_unit("aca_ptc_before_filing_gate", period)
        return ~refund_only & (files | (takes_up & (credit > 0)))
