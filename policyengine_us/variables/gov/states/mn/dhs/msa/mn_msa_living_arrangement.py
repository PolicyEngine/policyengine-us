from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class MNMSALivingArrangement(Enum):
    INDIVIDUAL_LIVING_ALONE = "Individual living alone"
    INDIVIDUAL_LIVING_WITH_OTHERS = "Individual living with others"
    COUPLE_LIVING_ALONE = "Couple living alone"
    COUPLE_LIVING_WITH_OTHERS = "Couple living with others"
    MEDICAID_FACILITY = "Medicaid facility"
    NONE = "Not in a qualifying arrangement"
    COUPLE_LIVING_ALONE_PRE_1994 = "Pre-1994 MSA couple living alone"
    COUPLE_LIVING_WITH_OTHERS_PRE_1994 = "Pre-1994 MSA couple living with others"

    @classmethod
    def is_couple(cls, arrangement):
        return (
            (arrangement == cls.COUPLE_LIVING_ALONE)
            | (arrangement == cls.COUPLE_LIVING_WITH_OTHERS)
            | cls.is_grandfathered(arrangement)
        )

    @classmethod
    def is_grandfathered(cls, arrangement):
        return (arrangement == cls.COUPLE_LIVING_ALONE_PRE_1994) | (
            arrangement == cls.COUPLE_LIVING_WITH_OTHERS_PRE_1994
        )


class mn_msa_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid living arrangement"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSALivingArrangement
    # Without an entry, a person or couple counts as living alone; users
    # modeling persons in shared housing, congregate care, or Medicaid
    # facilities should set this explicitly. That is reasonable for people who
    # live alone but may overstate benefits for elderly persons living with
    # relatives.
    default_value = MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE
    documentation = (
        "Without an entry, spouses who live together are a couple living alone "
        "if both are aged, blind or disabled, both are citizens or qualified "
        "noncitizens, and neither is in a Medicaid facility. Everyone else is "
        "an individual living alone. The formula takes a couple or a person as "
        "living alone even when others live in the home, so enter the "
        "arrangement of people who live with others. "
        "Set the same pre-1994 living arrangement for both spouses if they "
        "received MSA before January 1, 1994 and their eligibility has never "
        "been terminated for a full calendar month."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.3",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
        "https://www.house.mn.gov/hrd/pubs/pap_MSA.pdf#page=6",
    )

    def formula(person, period, parameters):
        # Minn. Stat. 256D.44 subd. 3(b) sets one standard for a "married
        # couple who live together". Combined Manual 0020.21 combines spouses'
        # incomes when both have an MSA basis of eligibility, and gives a
        # person with an ineligible spouse the standard for one person.
        qualifies = person("is_ssi_aged_blind_disabled", period.this_year) & person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        # The test for a Medicaid facility in mn_msa_payment_category. The
        # spouse at home keeps the standard for one person.
        federal_arrangement = person("ssi_federal_living_arrangement", period)
        in_medicaid_facility = person("is_in_medicaid_facility", period.this_year) | (
            federal_arrangement
            == federal_arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        both_qualify = (
            _ssi_couple_total(
                person,
                period.this_year,
                (qualifies & ~in_medicaid_facility).astype(int),
            )
            == 2
        )
        return where(
            both_qualify,
            MNMSALivingArrangement.COUPLE_LIVING_ALONE,
            MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE,
        )
