"""Rules that list the Social Security card types they accept."""

import numpy as np


def has_accepted_ssn_card_type(person, period, accepted_card_types):
    """Whether a rule's list of card types accepts each person's number.

    CITIZEN and NON_CITIZEN_VALID_EAD in the list accept a citizen's and a
    noncitizen's number that is valid for work. The second covers everyone
    has_ssn_valid_for_work finds, so a green card holder counts whether their
    card type is NON_CITIZEN_VALID_EAD or OTHER_NON_CITIZEN.

    A reform can change the list. Taking NON_CITIZEN_VALID_EAD out refuses
    green card holders too, but it refuses those whose card type is
    OTHER_NON_CITIZEN only if that isn't in the list either. OTHER_NON_CITIZEN
    or NONE in the list accepts everyone with that card type, with or without a
    number valid for work.
    """
    card_type = person("ssn_card_type", period)
    card_types = card_type.possible_values
    valid_for_work = person("has_ssn_valid_for_work", period)
    citizen = card_type == card_types.CITIZEN
    accepts = {
        name: np.isin(name, accepted_card_types) for name in card_types.__members__
    }
    return (
        (valid_for_work & citizen & accepts["CITIZEN"])
        | (valid_for_work & ~citizen & accepts["NON_CITIZEN_VALID_EAD"])
        | ((card_type == card_types.OTHER_NON_CITIZEN) & accepts["OTHER_NON_CITIZEN"])
        | ((card_type == card_types.NONE) & accepts["NONE"])
    )
