from policyengine_us.model_api import *


class own_long_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Own long-term capital loss carryover"
    unit = USD
    documentation = (
        "Long-term capital loss carried to the year from the person's own earlier "
        "years under 26 U.S.C. 1212(b)(1)(B), as a positive amount: Schedule D "
        "line 14, from line 13 of the Capital Loss Carryover Worksheet. A "
        "carryover from a terminated estate or trust goes in "
        "estate_or_trust_long_term_capital_loss_carryover instead. Leave a loss "
        "entered here out of long_term_capital_loss_carryover: the two add. Memo "
        "item: long_term_capital_gains already includes it as a loss, as Schedule "
        "D line 15 does. An amount entered for one year is projected to later "
        "years until the person enters a later amount here or in "
        "long_term_capital_loss_carryover. It counts up to the net loss of the "
        "last earlier year with entered gains (on a joint return, the spouses' "
        "together), less what has since been entered as left of that loss. So "
        "nothing counts after a year without a net loss, until a later year has "
        "one. That loss is projected too while the year's gains are blank. In it, "
        "a capital_gains total counts as a long-term loss, so an entry of what is "
        "left of a short-term loss in that total doesn't lower it. Amounts are "
        "stored to about seven digits, so a large one can be some cents off. It "
        "also stops when another person's entry sets the gains that include it to "
        "zero. A new loss from an estate or trust doesn't end it. After a year "
        "with a net loss, enter what is left of it."
    )

    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.long_term_capital_gains"
    reference = [
        dict(
            title="26 U.S. Code § 1212(b)(1)(B)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section1212&num=0&edition=prelim",
        ),
        dict(
            title="2025 Instructions for Schedule D (Form 1040), Capital Loss Carryover Worksheet—Lines 6 and 14",
            href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=10",
        ),
    ]
