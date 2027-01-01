from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_absent_spouse_total,
    _ssi_couple_total,
    _ssi_spouse_index,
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
    UNSETTLED = "Arrangement not settled"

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


def in_facility(person, period):
    """Whether the month counts as a stay in a Medicaid facility.

    Minn. Stat. 256D.44 subd. 4 keeps the home amount during a certified
    temporary absence, as SSI does (20 CFR 416.212).
    """
    federal = person("ssi_federal_living_arrangement", period)
    stay = person("is_in_medicaid_facility", period) & ~person(
        "ssi_temporary_institutionalization_applies", period
    )
    return stay | (federal == federal.possible_values.MEDICAL_TREATMENT_FACILITY)


def _has_basis(person, year):
    """Whether age or disability, and citizenship, allow somebody the aid."""
    return person("is_ssi_aged_blind_disabled", year) & person(
        "is_citizen_or_legal_immigrant", year
    )


def receives_ssi_during_stay(person, period, state_only_stay, own_countable, rate):
    """Whether somebody receives SSI, each spouse alone during a stay.

    When only Minnesota's entry records the stay, the model's SSI still counts
    the spouses together. 20 CFR 416.414(b)(3) counts "each individual's own
    countable income".
    """
    year = period.this_year
    apart = (_ssi_spouse_index(person, year) >= 0) & (
        _ssi_couple_total(person, year, state_only_stay) > 0
    )
    own_ssi = (
        person("is_ssi_eligible", period)
        & person("takes_up_ssi_if_eligible", year)
        & (own_countable < rate)
    )
    return where(apart, own_ssi, person("ssi", period) > 0)


def effective_arrangement(person, period):
    """Resolve a spouse's couple entry or a known stay for payment only."""
    own = person("mn_msa_living_arrangement", period)
    spouse = _ssi_spouse_index(person, period)
    other = own[max_(spouse, 0)]
    LA = own.possible_values
    share = (spouse >= 0) & (own == LA.UNSETTLED) & LA.is_couple(other)
    # Index the original enum array so comparisons retain the enum type.
    effective = own[where(share, spouse, np.arange(person.count))]
    # Another household's entry can suppress the formula below. As there, a
    # resident waits only for a shared home of a relative who can get the aid.
    no_others = person.household.nb_persons() == 1 + (spouse >= 0)
    basis = _has_basis(person, period.this_year)
    waits = ~no_others & (person.spm_unit.sum(basis) > basis)
    in_care = in_facility(person, period)
    resident = (own == LA.UNSETTLED) & in_care & ~waits
    effective[resident] = LA.INDIVIDUAL_LIVING_ALONE.index
    # While one spouse is in care, the other one alone at home has the standard
    # (Combined Manual 0020.21) and the SSI rate (20 CFR 416.414(b)(3)) for one
    # person.
    in_care = in_care | (own == LA.MEDICAID_FACILITY)
    spouse_in_care = (spouse >= 0) & in_care[max_(spouse, 0)]
    at_home = (own == LA.UNSETTLED) & ~in_care & spouse_in_care & no_others
    effective[at_home] = LA.INDIVIDUAL_LIVING_ALONE.index
    return effective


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


def unsettled_amounts(period, parameters):
    """The amounts for somebody whose arrangement is UNSETTLED.

    The state pays a separate household the standard for living alone and
    everyone else in a shared home a lower one. Without an entry that tells
    them apart, a higher standard would move the second group further from the
    law and a lower one the first. The same goes for people without an entry
    in a simulation where somebody else has one, because the formula for the
    arrangement doesn't run for them. So the amounts stay as they were before
    the increases from 2012 to 2023 and in 2027 were added: those of 2011
    until 2023, and those of 2026 from 2027.
    """
    if period.start.year < 2024:
        period = "2011-01-01"
    elif period.start.year > 2026:
        period = "2026-12-31"
    return parameters(period).gov.states.mn.dhs.msa


class mn_msa_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "Minnesota Supplemental Aid living arrangement"
    definition_period = MONTH
    defined_for = StateCode.MN
    possible_values = MNMSALivingArrangement
    # Without any entry, the formula reads the arrangement from the household.
    # The default is for people without an entry in a simulation that has one.
    # A spouse's couple entry can still settle their payment.
    default_value = MNMSALivingArrangement.UNSETTLED
    documentation = (
        "An entered arrangement counts from its month until the next entry, "
        "even one for somebody else in the simulation. "
        "Without an entry for the month or an earlier one, spouses who live "
        "together are a couple if both are aged, blind or disabled, both are "
        "citizens or qualified noncitizens, and neither is in a Medicaid "
        "facility. Everyone else is an individual. A person or couple lives "
        "with others if anybody except the spouse shares the household, their "
        "own minor children included, or if the federal SSI living "
        "arrangement is another person's household. Somebody in a Medicaid "
        "facility does not count as sharing the household. From 2019, people "
        "with SSI of their own count as living alone if homeless (is_homeless) "
        "or displaced (mn_msa_is_displaced_by_disaster for either member "
        "of a qualifying couple), unless SSI places them in another person's "
        "household. From April 2024, displacement requires the person's "
        "own SSI arrangement A (OWN_HOUSEHOLD). Homelessness still qualifies "
        "a child in the parental household (arrangement C). "
        "A homeless child also counts as living alone when parental income "
        "alone prevents an SSI payment. "
        "Since January 2018 the state also treats a person in a shared home "
        "as living alone if they are a separate household: somebody who 'Is "
        "subject to an individual written lease or rental agreement', "
        "'Purchases, prepares, and eats meals separately from others in the "
        "household' and 'Has exclusive use of part of the residence' "
        "(Combined Manual 0020.21, Bulletin 17-69-01). That excludes "
        "somebody in another person's household for SSI. The model reads "
        "people in one SPM unit as eating together, so they live with "
        "others. When only people of other SPM units share the home, "
        "the arrangement is UNSETTLED until something settles it. "
        "The aid then stays as it was before the model told shared homes "
        "apart: each person, spouses included, counts as living alone, on the "
        "amounts of 2011 until 2023 and of 2026 from 2027, and an SSI "
        "recipient's other income still counts. The same goes for somebody in "
        "a Medicaid facility if an aged, blind or disabled member of their SPM "
        "unit has such a home. To settle it, enter "
        "INDIVIDUAL_LIVING_ALONE or COUPLE_LIVING_ALONE for a separate "
        "household, enter INDIVIDUAL_LIVING_WITH_OTHERS or "
        "COUPLE_LIVING_WITH_OTHERS for anyone else, or put people who eat "
        "together into one SPM unit. "
        "An entry for one person turns the formula off for "
        "everyone in the simulation from that month on. For payment, an "
        "UNSETTLED person takes a co-resident spouse's couple arrangement, "
        "including a pre-1994 arrangement. An individual entry never carries "
        "over. A Medicaid facility stay counts by month. Enter "
        "is_in_medicaid_facility for the months in care or enter "
        "MEDICAID_FACILITY and the home arrangement again on discharge. "
        "Enter ssi_temporary_institutionalization_applies for a certified "
        "stay of at most three months, which keeps the home amount. "
        "A resident needs no separate arrangement entry unless an aged, blind "
        "or disabled relative lives in a home with others. A spouse left "
        "alone at home needs none either. Other UNSETTLED "
        "people keep the earlier amounts. "
        "In 2026 this prevents $1,122 excess aid for a December-only stay "
        "after sharing a home and can restore $1,224 a year for a resident "
        "with a younger spouse at home. The 2023 allowance adds $384 for "
        "a full year on facility SSI. During a stay, each spouse's aid counts "
        "only their own income. For residents without SSI, House Research "
        "omits the statutory $20 and $65 exclusions. "
        "Set mn_msa_received_since_before_1994 for both spouses if they "
        "received MSA before January 1, 1994 and their eligibility has never "
        "been terminated for a full calendar month. For 2012 through 2018 "
        "this adds $180 a year alone, or up to $3,156 with others while SSI "
        "pays its reduced rate."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.3",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=5",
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
        qualifies = _has_basis(person, period.this_year)
        # The test for a Medicaid facility in mn_msa_payment_category. The
        # spouse at home keeps the standard for one person.
        federal_arrangement = person("ssi_federal_living_arrangement", period)
        in_medicaid_facility = in_facility(person, period)
        both_qualify = (
            _ssi_couple_total(
                person,
                period.this_year,
                (qualifies & ~in_medicaid_facility).astype(int),
            )
            == 2
        )
        # Subd. 3(c) and (d) set lower standards for a person or couple who
        # resides with others. Combined Manual 0020.21 counts "minor children
        # but excluding spouse", and SSI's arrangement B, another person's
        # household. Whoever is in a Medicaid facility is not in the home.
        at_home = (~in_medicaid_facility).astype(int)
        self_and_spouse = _ssi_couple_total(person, period.this_year, at_home)
        shares_home = person.household.sum(at_home) > self_and_spouse
        if period.start.year >= 2019:
            # Social Security assigns homeless people to arrangement A
            # (POMS SI 00835.060 E.1). That
            # includes a child with a parent, because a family without a
            # residence isn't a household (SI 01310.140 A), although the
            # model's SSI has its own arrangement for the child. The $30 in a
            # Medicaid facility (arrangement D) doesn't count, and SSI's
            # reduced rate (arrangement B) still means living with others,
            # below. A spouse's SSI counts only for a couple in the community.
            # Displacement applies to the guests, not their hosts.
            ssi = person("ssi", period)
            own_ssi = (ssi > 0) & ~in_medicaid_facility
            receives_ssi = where(
                both_qualify,
                _ssi_couple_total(person, period.this_year, own_ssi.astype(int)) > 0,
                own_ssi,
            )
            homeless = person.household("is_homeless", period.this_year)
            displaced = person("mn_msa_is_displaced_by_disaster", period)
            displaced = where(
                both_qualify,
                _ssi_couple_total(person, period.this_year, displaced.astype(int)) > 0,
                displaced,
            )
            # Combined Manual 0020.21 (April 2024, p. 17, and January 2026,
            # pp. 4-5) specifies arrangement A for disaster displacement. The
            # edition of March 2019 only asks for the full rate, which C has,
            # too. Apply it individually after sharing the report.
            if period.start >= instant("2024-04-01"):
                displaced = displaced & (
                    federal_arrangement
                    == federal_arrangement.possible_values.OWN_HOUSEHOLD
                )
            # SI 01310.140 B.1.b excludes parental deeming without a residence.
            # Only restore the arrangement here. SSI itself is unchanged.
            deemed = person(
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
            )
            child_without_ssi = (
                homeless
                & ~in_medicaid_facility
                & (person("age", period.this_year) < 18)
                & (ssi == 0)
                & person("is_ssi_eligible", period)
                & person("takes_up_ssi_if_eligible", period.this_year)
                & (deemed > 0)
                & (person("uncapped_ssi", period) + deemed > 0)
            )
            shares_home = shares_home & ~(
                ((homeless | displaced) & receives_ssi) | child_without_ssi
            )
        # A spouse who lived apart all year isn't in the home.
        away = _ssi_absent_spouse_total(person, period.this_year, at_home)
        shares_home = shares_home & (
            person.household.sum(at_home) - away > self_and_spouse
        )
        in_anothers_home = (
            federal_arrangement
            == federal_arrangement.possible_values.ANOTHER_PERSONS_HOUSEHOLD
        )
        with_others = shares_home | in_anothers_home
        couple_with_others = (
            _ssi_couple_total(person, period.this_year, with_others.astype(int)) > 0
        )
        # Since January 2018 a separate household in a shared home counts as
        # living alone: an individual written lease, separate meals and
        # exclusive use of part of the residence (Bulletin 17-69-01). The
        # entries rule it out for people who share an SPM unit, which the model
        # reads as eating together, as in SNAP, and in SSI's arrangement B. For
        # the groups of subd. 2 the lease makes no difference.
        settled = (
            in_anothers_home
            | (person.spm_unit.sum(at_home) > self_and_spouse)
            | person("mn_msa_housing_assistance_eligible", period)
            | person("mn_msa_hcbs_waiver_eligible", period)
            | person("mn_msa_housing_support_plan_approved", period)
        )
        settled = where(
            both_qualify,
            _ssi_couple_total(person, period.this_year, settled.astype(int)) > 0,
            settled,
        )
        unsettled = (
            shares_home & ~settled & ~in_medicaid_facility & (period.start.year >= 2018)
        )
        # The aid of somebody in a Medicaid facility waits for the same entry if
        # a relative at home can get the aid, too, so that the family's total
        # doesn't move further from the law.
        unsettled = unsettled | (
            in_medicaid_facility & person.spm_unit.any(unsettled & qualifies)
        )
        continuous = person("mn_msa_received_since_before_1994", period)
        pre_1994 = both_qualify & (
            _ssi_couple_total(person, period.this_year, continuous.astype(int)) == 2
        )
        # mn_msa_payment_category applies the facility standard and the
        # exceptions of subd. 2.
        return select(
            [
                unsettled,
                in_medicaid_facility,
                pre_1994 & couple_with_others,
                pre_1994,
                both_qualify & couple_with_others,
                both_qualify,
                with_others,
            ],
            [
                MNMSALivingArrangement.UNSETTLED,
                MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE,
                MNMSALivingArrangement.COUPLE_LIVING_WITH_OTHERS_PRE_1994,
                MNMSALivingArrangement.COUPLE_LIVING_ALONE_PRE_1994,
                MNMSALivingArrangement.COUPLE_LIVING_WITH_OTHERS,
                MNMSALivingArrangement.COUPLE_LIVING_ALONE,
                MNMSALivingArrangement.INDIVIDUAL_LIVING_WITH_OTHERS,
            ],
            default=MNMSALivingArrangement.INDIVIDUAL_LIVING_ALONE,
        )
