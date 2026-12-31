from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class is_usda_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    documentation = (
        "Meets the benefit-receipt half of the SNAP 'elderly or disabled "
        "member' definition (7 CFR 271.2), which counts any SSI receipt, "
        "whether based on age, blindness, or disability. Paragraph (3) also "
        "counts state supplements based on SSI blindness or disability, here "
        "those paid in every month of the year."
    )
    label = "USDA disabled status"
    reference = "https://www.ecfr.gov/current/title-7/section-271.2"

    def formula(person, period, parameters):
        programs = parameters(period).gov.usda.disabled_programs
        # Each entry is truthiness-tested: boolean flags count when true,
        # and amount entries (ssi, social_security_disability) count when
        # positive over the period.
        received = [add(person, period, [program]) > 0 for program in programs]
        qualifies = np.logical_or.reduce(received)
        # The state supplements are modeled from the first modeled year on.
        if period.start.year < FIRST_MODELED_YEAR:
            return qualifies

        blind_or_disabled = person("is_blind", period) | person(
            "is_ssi_disabled", period
        )
        if not np.any(blind_or_disabled & ~qualifies):
            return qualifies

        supplements = parameters(period).gov.usda.state_supplement_programs
        simulation = person.simulation
        amounts = ["ssi_countable_income_monthly", "uncapped_ssi", "ssi_if_takes_up"]
        paid = []
        for month in period.get_subperiods(MONTH):
            # Once anybody enters one of these amounts, the engine stores zero for
            # everybody who left it blank (PolicyEngine/policyengine-core#810). A
            # supplement calculated from that zero shows nothing.
            entries = [("ssi_countable_income", period)]
            entries += [(name, month) for name in amounts]
            blank = np.logical_or.reduce(
                [
                    has_input_for_period(simulation, name, when)
                    & ~reported(person, name, when)
                    for name, when in entries
                ]
            )
            # People who get SSI qualify above. Anybody else with a federal payment
            # due doesn't take it up, so a calculated supplement to it isn't paid
            # either. A supplement that was entered counts in both cases.
            calculated_counts = ~blank & (person("ssi_if_takes_up", month) <= 0)
            # Round to cents, so that a remainder of the subtraction isn't a payment.
            paid.append(
                np.logical_or.reduce(
                    [
                        (np.round(add(person, month, [program]), 2) > 0)
                        & (
                            calculated_counts
                            | has_input_for_period(simulation, program, month)
                        )
                        for program in supplements
                    ]
                )
            )
        # The status holds for the whole year, so every month has to be paid.
        receives_supplement = np.logical_and.reduce(paid)
        return qualifies | (blind_or_disabled & receives_supplement)
