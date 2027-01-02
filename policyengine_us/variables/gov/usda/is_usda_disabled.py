from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda._ssi_entries_of_others import (
    rests_on_another_entry,
    spouse_left_out,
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
        "those paid in every month of the year. Connecticut SSP and "
        "Nebraska AABD must be entered because calculating rent after "
        "housing assistance can require this status."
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
        spouses_found = ~spouse_left_out(person, period)
        paid = []
        for month in period.get_subperiods(MONTH):
            # A supplement that rests on a zero from another home's entry shows
            # nothing, for the amounts that rests_on_another_entry checks.
            # People who get SSI qualify above. Anybody else with a federal payment
            # due doesn't take it up, so a calculated supplement to it isn't paid
            # either. A supplement that was entered counts in both cases.
            calculated_counts = (
                spouses_found
                & ~rests_on_another_entry(person, month, parameters)
                & (person("ssi_if_takes_up", month) <= 0)
            )
            paid_this_month = person.filled_array(False)
            for program in supplements:
                entered = has_input_for_period(simulation, program, month)
                # Check before asking for rent, even if another formula
                # has already calculated and cached this payment.
                if program in ("ct_ssp_person", "ne_aabd") and not entered:
                    continue
                amount = add(person, month, [program])
                # Ignore sub-cent remainders from subtracting income.
                paid_this_month |= (np.round(amount, 2) > 0) & (
                    calculated_counts | entered
                )
            paid.append(paid_this_month)
        # The status holds for the whole year, so every month has to be paid.
        receives_supplement = np.logical_and.reduce(paid)
        return qualifies | (blind_or_disabled & receives_supplement)
