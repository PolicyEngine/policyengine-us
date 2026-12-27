from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class has_ssn_valid_for_work(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has a Social Security number valid for work"
    documentation = (
        "Whether the person has a Social Security number that is valid for "
        "work: one issued to a US citizen, or to a noncitizen the law allows to "
        "work. True for the card types CITIZEN and NON_CITIZEN_VALID_EAD. True "
        "for OTHER_NON_CITIZEN only when immigration_status is one that allows "
        "work by itself, such as LEGAL_PERMANENT_RESIDENT, REFUGEE or ASYLEE. "
        "The model assumes these people have applied for their number. For "
        "someone who has none, give the card type NONE, or has_tin false if "
        "they have no ITIN either: has_tin false makes this false whatever the "
        "card type and status. OTHER_NON_CITIZEN with the default status, "
        "CITIZEN, means that no status was given, so it is false. From 2026 a "
        "separate test decides whether some credits can be refunded to a "
        "noncitizen; see "
        "refundable_credits_denied_by_immigration_status."
    )
    reference = (
        # Subclause (I): numbers for noncitizens the law allows to work.
        "https://uscode.house.gov/us/usc/t42/s405/#c-2-B-i",
        "https://www.ecfr.gov/current/title-20/section-422.104",
        "https://www.ecfr.gov/current/title-8/section-274a.12",
    )

    def formula(person, period, parameters):
        card_type = person("ssn_card_type", period)
        card_types = card_type.possible_values
        always_valid = (card_type == card_types.CITIZEN) | (
            card_type == card_types.NON_CITIZEN_VALID_EAD
        )
        # The card type OTHER_NON_CITIZEN covers green card holders, whose
        # numbers are valid for work, and people with only an individual
        # taxpayer identification number. Immigration status tells them apart.
        # The tax laws ask how a number was issued, so a status that brings
        # permission to work counts even if the permission must be renewed.
        p = parameters(period).gov.dhs.immigration
        status = person("immigration_status", period)
        works_by_status = np.isin(status.decode_to_str(), p.work_authorized_status)
        other_noncitizen = card_type == card_types.OTHER_NON_CITIZEN
        # False only for a person entered as having neither a social security
        # number nor an ITIN. Left blank, it is true.
        has_number = has_taxpayer_number(person, period)
        return has_number & (always_valid | (other_noncitizen & works_by_status))
