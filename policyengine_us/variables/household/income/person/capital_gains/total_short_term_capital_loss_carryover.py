from policyengine_us.model_api import *
from policyengine_us.variables.household.income.person.capital_gains._carryover_entries import (
    carryover_from_entries,
)


class total_short_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Short-term capital loss carryover from all origins"
    unit = USD
    documentation = (
        "Short-term capital loss carried to the year, as a positive amount: "
        "Schedule D line 6 plus any carryover on Schedule K-1 (Form 1041), box "
        "11, code C, which is part of Schedule D line 5. The sum of "
        "own_short_term_capital_loss_carryover and "
        "estate_or_trust_short_term_capital_loss_carryover. Memo item: "
        "short_term_capital_gains already includes it as a loss, as Schedule D "
        "line 7 does, so it does not change gross income."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="26 U.S. Code § 1212(b)(1)(A)",
            href="https://www.law.cornell.edu/uscode/text/26/1212#b_1_A",
        ),
        dict(
            title="26 U.S. Code § 642(h)(1)",
            href="https://www.law.cornell.edu/uscode/text/26/642#h_1",
        ),
        dict(
            title="2025 Instructions for Schedule K-1 (Form 1041) for a Beneficiary Filing Form 1040 or 1040-SR, Box 11, Codes C and D",
            href="https://www.irs.gov/pub/irs-prior/i1041sk1--2025.pdf#page=3",
        ),
    ]

    def formula(person, period, parameters):
        return carryover_from_entries(
            person,
            period,
            "short_term_capital_gains",
            [
                "own_short_term_capital_loss_carryover",
                "estate_or_trust_short_term_capital_loss_carryover",
            ],
        )
