from policyengine_us.model_api import *
from policyengine_us.variables.household.income.person.capital_gains._carryover_entries import (
    carryover_from_entries,
)


class total_long_term_capital_loss_carryover(Variable):
    value_type = float
    entity = Person
    label = "Long-term capital loss carryover from all origins"
    unit = USD
    documentation = (
        "Long-term capital loss carried to the year, as a positive amount: "
        "line 5 of the 28% Rate Gain Worksheet and line 16 of the "
        "Unrecaptured Section 1250 Gain Worksheet, which take Schedule D line "
        "14 and Schedule K-1 (Form 1041), box 11, code D. The sum of "
        "own_long_term_capital_loss_carryover, "
        "estate_or_trust_long_term_capital_loss_carryover and "
        "long_term_capital_loss_carryover, which holds an amount whose origin "
        "isn't entered. A loss entered in two of them counts twice. Memo item: "
        "long_term_capital_gains already includes it as a loss, as Schedule D "
        "line 15 does, so it does not change gross income."
    )
    definition_period = YEAR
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
            title="26 U.S. Code § 642(h)(1)",
            href="https://www.law.cornell.edu/uscode/text/26/642#h_1",
        ),
        dict(
            title="2025 Instructions for Schedule D (Form 1040), 28% Rate Gain Worksheet, line 5, and Unrecaptured Section 1250 Gain Worksheet, line 16 #page 11,13",
            href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=11",
        ),
    ]

    def formula(person, period, parameters):
        return carryover_from_entries(
            person,
            period,
            "long_term_capital_gains",
            own=[
                "long_term_capital_loss_carryover",
                "own_long_term_capital_loss_carryover",
            ],
            trust="estate_or_trust_long_term_capital_loss_carryover",
        )
