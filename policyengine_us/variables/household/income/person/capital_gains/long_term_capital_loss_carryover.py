from policyengine_us.model_api import *
from policyengine_us.tools.capital_loss_carryover import (
    UNENTERED_CAPITAL_LOSS_CARRYOVER,
)


class long_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital loss carryover"
    unit = USD
    documentation = (
        "Long-term capital loss carried to the year, as a positive amount: the "
        "person's own carryover under 26 U.S.C. 1212(b)(1)(B), on Schedule D "
        "line 14, plus any carryover allowed under 26 U.S.C. 642(h)(1) from "
        "the final year of an estate or trust, on Schedule K-1 (Form 1041), "
        "box 11, code D, which is part of Schedule D line 12. Together they "
        "are line 5 of the 28% Rate Gain Worksheet and line 16 of the "
        "Unrecaptured Section 1250 Gain Worksheet. The sum of "
        "own_long_term_capital_loss_carryover and "
        "estate_or_trust_long_term_capital_loss_carryover. Simulation and "
        "Microsimulation file an entered total as the person's own carryover, "
        "so it uprates. A zero total clears each part omitted for the same "
        "person and year. Each entered part keeps its amount. A later set_input call "
        "replaces both parts for the year, including when it sets a zero. "
        "Direct Core simulations use an entered total for that person and year. "
        "Use the split inputs for Core projections. Memo item: "
        "long_term_capital_gains already includes it as a loss, as Schedule D "
        "line 15 does, so it does not "
        "change gross income. It reduces collectibles_gain_or_loss and "
        "section_1202_gain in the 28-percent rate gain, and what they do not "
        "absorb reduces unrecaptured_section_1250_gain_before_losses."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="26 U.S. Code § 1(h)(4)(B)(iii)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section1&num=0&edition=prelim",
        ),
        dict(
            title="26 U.S. Code § 1212(b)(1)(B)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section1212&num=0&edition=prelim",
        ),
        dict(
            title="26 U.S. Code § 642(h)(1)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section642&num=0&edition=prelim",
        ),
        dict(
            title="2025 Instructions for Schedule D (Form 1040), Capital Loss Carryover Worksheet, 28% Rate Gain Worksheet and Unrecaptured Section 1250 Gain Worksheet #page 10-11,13",
            href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=10",
        ),
        dict(
            title="2025 Instructions for Schedule K-1 (Form 1041) for a Beneficiary Filing Form 1040 or 1040-SR, Box 11, Codes C and D",
            href="https://www.irs.gov/pub/irs-prior/i1041sk1--2025.pdf#page=3",
        ),
    ]

    def formula(person, period, parameters):
        override = person("long_term_capital_loss_carryover_override", period)
        return where(
            override != UNENTERED_CAPITAL_LOSS_CARRYOVER,
            override,
            person("own_long_term_capital_loss_carryover", period)
            + person("estate_or_trust_long_term_capital_loss_carryover", period),
        )
