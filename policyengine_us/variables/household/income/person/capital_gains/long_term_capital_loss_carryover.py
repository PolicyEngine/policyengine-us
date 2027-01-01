from policyengine_us.model_api import *


class long_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital loss carryover whose origin isn't entered"
    unit = USD
    documentation = (
        "Long-term capital loss carried to the year under 26 U.S.C. 1212(b)(1)(B), "
        "as a positive amount: Schedule D line 14 plus any carryover on Schedule "
        "K-1 (Form 1041), box 11, code D, from the final year of an estate or "
        "trust (line 5 of the 28% Rate Gain Worksheet and line 16 of the "
        "Unrecaptured Section 1250 Gain Worksheet), when the two aren't entered "
        "apart. Enter a loss once: here, or in "
        "own_long_term_capital_loss_carryover and "
        "estate_or_trust_long_term_capital_loss_carryover. "
        "total_long_term_capital_loss_carryover adds the three, and formulas use "
        "that total. Memo item: long_term_capital_gains already includes it as a "
        "loss, as Schedule D line 15 does, so it does not change gross income. It "
        "reduces collectibles_gain_or_loss and section_1202_gain in the 28-percent "
        "rate gain, and what they do not absorb reduces "
        "unrecaptured_section_1250_gain_before_losses. An amount entered for one "
        "year is projected to later years until the person enters a later amount "
        "here or in own_long_term_capital_loss_carryover. It counts up to the net "
        "loss of the last earlier year with entered gains (on a joint return, the "
        "spouses' together), less what has since been entered as left of that "
        "loss. So nothing counts after a year without a net loss, until a later "
        "year has one. That loss is projected too while the year's gains are "
        "blank. In it, a capital_gains total counts as a long-term loss, so an "
        "entry of what is left of a short-term loss in that total doesn't lower "
        "it. Amounts are stored to about seven digits, so a large one can be some "
        "cents off. It also stops when another person's entry sets the gains that "
        "include it to zero. A new loss from an estate or trust doesn't end it. "
        "After a year with a net loss, enter what is left of it."
    )

    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.long_term_capital_gains"
    reference = [
        dict(
            title="26 U.S. Code § 1(h)(4)(B)(iii)",
            href="https://www.law.cornell.edu/uscode/text/26/1#h_4_B_iii",
        ),
        dict(
            title="26 U.S. Code § 1212(b)(1)(B)",
            href="https://www.law.cornell.edu/uscode/text/26/1212#b_1_B",
        ),
        dict(
            title="2025 Instructions for Schedule D (Form 1040), 28% Rate Gain Worksheet—Line 18, line 5",
            href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=11",
        ),
    ]
