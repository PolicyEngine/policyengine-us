from policyengine_us.model_api import *
from policyengine_us.tools.capital_loss_carryover import (
    UNENTERED_CAPITAL_LOSS_CARRYOVER,
)


class short_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Short-term capital loss carryover"
    unit = USD
    documentation = (
        "Short-term capital loss carried to the year, as a positive amount: "
        "the person's own carryover under 26 U.S.C. 1212(b)(1)(A), on "
        "Schedule D line 6, plus any carryover allowed under 26 U.S.C. "
        "642(h)(1) from the final year of an estate or trust, on Schedule K-1 "
        "(Form 1041), box 11, code C, which is part of Schedule D line 5. The "
        "sum of own_short_term_capital_loss_carryover and "
        "estate_or_trust_short_term_capital_loss_carryover. Simulation and "
        "Microsimulation file an entered total as the person's own carryover, "
        "so it uprates. A zero total clears each part omitted for the same "
        "person and year. Each entered part keeps its amount. A later set_input call "
        "replaces both parts for the year, including when it sets a zero. "
        "Direct Core simulations use an entered total for that person and year. "
        "Use the split inputs for Core projections. Memo item: "
        "short_term_capital_gains already includes it as a loss, as Schedule D "
        "line 7 does, so it does not "
        "change gross income or the net short-term capital loss on line 6 of "
        "the 28% Rate Gain Worksheet. The Arizona property tax credit adds it "
        "back."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="26 U.S. Code § 1212(b)(1)(A)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section1212&num=0&edition=prelim",
        ),
        dict(
            title="26 U.S. Code § 642(h)(1)",
            href="https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section642&num=0&edition=prelim",
        ),
        dict(
            title="2025 Instructions for Schedule D (Form 1040), Capital Loss Carryover Worksheet and 28% Rate Gain Worksheet #page 10-11",
            href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=10",
        ),
        dict(
            title="2025 Instructions for Schedule K-1 (Form 1041) for a Beneficiary Filing Form 1040 or 1040-SR, Box 11, Codes C and D",
            href="https://www.irs.gov/pub/irs-prior/i1041sk1--2025.pdf#page=3",
        ),
    ]

    def formula(person, period, parameters):
        override = person("short_term_capital_loss_carryover_override", period)
        return where(
            override != UNENTERED_CAPITAL_LOSS_CARRYOVER,
            override,
            person("own_short_term_capital_loss_carryover", period)
            + person("estate_or_trust_short_term_capital_loss_carryover", period),
        )
