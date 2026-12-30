from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class is_usda_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    documentation = (
        "Meets the benefit-receipt half of the SNAP 'elderly or disabled "
        "member' definition (7 CFR 271.2), which counts any SSI receipt, "
        "whether based on age, blindness, or disability. Paragraph (3) also "
        "counts state supplements based on SSI blindness or disability, here "
        "those paid in more than half of the year's months."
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
        # Round to cents, so that a remainder of the subtraction isn't a payment.
        paid = [
            np.logical_or.reduce(
                [
                    np.round(add(person, month, [program]), 2) > 0
                    for program in supplements
                ]
            )
            for month in period.get_subperiods(MONTH)
        ]
        # The status holds for the whole year, so most months have to be paid.
        receives_supplement = np.sum(paid, axis=0) > MONTHS_IN_YEAR / 2
        return qualifies | (blind_or_disabled & receives_supplement)
