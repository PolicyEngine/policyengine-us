from policyengine_core.data_storage.store_history import next_sequence_number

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


def has_entry_up_to(person, period):
    """Whether an arrangement was entered for this month or an earlier one.

    Core stores one person's entry as an entry for everyone, with the default
    for the others, so this can't tell whose arrangement was entered.
    """
    name = "mn_msa_living_arrangement"
    simulation = person.simulation
    # The answer depends on which months hold an entry. Core has no public
    # method to record that. This is the record it makes when it carries an
    # entry forward, so an entry that a branch adds later, for any month,
    # drops what the branch calculated without it.
    simulation._get_store_history().record_derived(name, next_sequence_number())
    entries = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    return any(entry.start <= period.start for entry in entries)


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
        "An entered arrangement counts from its month until the next entry. "
        "Without an entry for the month or an earlier one, spouses who live "
        "together are a couple living alone if both are aged, blind or "
        "disabled, both are citizens or qualified noncitizens, and neither is "
        "in a Medicaid facility. Everyone else is an individual living alone. "
        "The formula takes a couple or a person as living alone even when "
        "others live in the home, so enter the arrangement of people who live "
        "with others. An entry for one person turns the formula off for "
        "everyone in the simulation from that month on. People without an "
        "entry, married couples included, then count as individuals living "
        "alone, so enter everyone's arrangement for the same months. "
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
        if has_entry_up_to(person, period):
            # Without a result, Core carries the latest entry forward, as it
            # does for a variable without a formula.
            return None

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
