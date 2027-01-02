from policyengine_us.model_api import *


def turns_down_federal_credit(tax_unit, period, parameters):
    # A reform that abolishes the credit leaves no advance credit to accept.
    ab = getattr(parameters(period).gov, "abolitions", None)
    if ab is not None and "aca_ptc" in ab and bool(ab["aca_ptc"]):
        return np.zeros(tax_unit.count, dtype=bool)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    return joint & tax_unit("aca_joint_return_refund_only", period)


class aca_joint_return_refund_only(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = "Joint return filed only to recover withholding or estimated tax"
    documentation = (
        "Report true only if the couple files a joint return solely to recover "
        "income tax withheld or estimated tax paid. Claiming a refundable "
        "credit or reconciling advance premium tax credit payments goes beyond "
        "that purpose. False or omitted means no such report. An answer "
        "applies only to the year it is entered for. This describes the "
        "couple's own return, independent of any potential claimant's "
        "dependent_claimant_filing_exception."
    )
    reference = (
        # Joint Return Test, Example 3
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
        "https://uscode.house.gov/us/usc/t26/s36B/#a",
    )

    def formula(tax_unit, period, parameters):
        # Each year's return has its own purpose. Without a formula, the engine
        # would carry an earlier year's answer into this year.
        return False
