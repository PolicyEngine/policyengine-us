from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    possible_parent,
)


class ne_adc_lpr_former_refugee_or_asylee(Variable):
    value_type = bool
    entity = Person
    label = (
        "Nebraska ADC permanent resident was admitted as a refugee or granted asylum"
    )
    definition_period = YEAR
    default_value = False
    documentation = (
        "Confirm prior refugee admission or asylum when status history is missing. "
        "The broader SNAP exempt category alone does not establish either status. "
        "This only waives the ADC waiting period."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t8/s1613/#b-1",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=1",
    )


class NEADCLPRPriorCategory(Enum):
    UNKNOWN = "No documented category"
    AMERASIAN = "Qualifying Amerasian immigrant admission"
    IRAQI_AFGHAN_SPECIAL_IMMIGRANT = "Iraqi or Afghan special immigrant admission"
    TRAFFICKING_VICTIM = "Documented victim of a severe form of trafficking"


class ne_adc_lpr_prior_category(Variable):
    value_type = Enum
    possible_values = NEADCLPRPriorCategory
    default_value = NEADCLPRPriorCategory.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Documented Nebraska ADC waiting-period category for a permanent resident"
    documentation = (
        "Confirm a qualifying admission or prior status verified for this benefit "
        "year. A pending T application or a general SNAP exemption is insufficient. "
        "For former refugees or asylees use ne_adc_lpr_former_refugee_or_asylee."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t8/s1613/#b-1",
        "https://uscode.house.gov/us/usc/t22/s7105/#b-1",
        "https://www.govinfo.gov/content/pkg/PLAW-111publ118/pdf/PLAW-111publ118.pdf",
    )


class ne_adc_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person meets Nebraska ADC immigration requirements"
    documentation = (
        "Set this directly for a person who qualifies under an immigration "
        "exception that the available immigration inputs do not capture. "
        "For a known military determination set is_snap_alien_military_connected "
        "on the child, including false for a denial. Without parent IDs or "
        "counts, service alone cannot distinguish a child from a niece. "
        "Confirm is_parent for a sole possible child in the same ADC unit."
    )
    definition_period = YEAR
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=1",
        "https://uscode.house.gov/us/usc/t8/s1613/#b",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=160",
    )

    def formula(person, period, parameters):
        return person("is_citizen_or_legal_immigrant", period) & passes_waiting_period(
            person, period, parameters
        )


def passes_waiting_period(person, period, parameters):
    status = person("immigration_status", period)
    is_permanent_resident = status == status.possible_values.LEGAL_PERMANENT_RESIDENT
    years_in_status = person("years_since_us_entry", period)
    wait = parameters(period).gov.hhs.tanf.five_year_bar_years
    # The credited quarters follow the same federal rule as the SNAP input.
    quarters = person("snap_alien_qualifying_quarters", period)
    passes_permanent_resident_test = (years_in_status >= wait) | (quarters >= 40)
    # Both monthly ADC tests apply this annual screen from July 2015.
    if np.any(is_permanent_resident & ~passes_permanent_resident_test):
        passes_permanent_resident_test |= _prior_status_exception(
            person, period
        ) | _military_connection(person, period, parameters)
    return ~is_permanent_resident | passes_permanent_resident_test


def _entered(person, name, period):
    # Core fills missing rows with the default when another person answers.
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return False
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    default_period = getattr(simulation, "_ltss_builder_default_period", None)
    if default_period is None:
        default_period = simulation.default_input_period
    entered = []
    for inputs in people.values():
        value = (inputs or {}).get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        elif str(default_period) != str(period):
            # An undated current status cannot override a dated prior status.
            value = None
        entered.append(value is not None)
    # A complete array supplied outside a situation applies to every row.
    if not any(entered) or person.count % len(entered):
        return True
    return np.tile(entered, person.count // len(entered))


def _prior_status_exception(person, period):
    # 468 NAC 2-003(B)(ii). As in Virginia TANF, inspect supplied years only.
    exempt = person("ne_adc_lpr_former_refugee_or_asylee", period).copy()
    category = person("ne_adc_lpr_prior_category", period)
    categories = category.possible_values
    exempt |= (
        (category == categories.AMERASIAN)
        | (category == categories.IRAQI_AFGHAN_SPECIAL_IMMIGRANT)
        | (category == categories.TRAFFICKING_VICTIM)
    )
    simulation = person.simulation
    for name in ("immigration_status", "immigration_status_str"):
        holder = simulation.get_holder(name)
        for prior in holder.get_input_periods(simulation.branch_name):
            if prior.start < period.start:
                original = person(name, prior)
                statuses = original.possible_values
                qualifies = (
                    (original == statuses.REFUGEE)
                    | (original == statuses.ASYLEE)
                    | (original == statuses.DEPORTATION_WITHHELD)
                    | (original == statuses.CUBAN_HAITIAN_ENTRANT)
                )
                if name == "immigration_status_str":
                    # A supplied enum wins only for that person in that year.
                    qualifies &= np.logical_not(
                        _entered(person, "immigration_status", prior)
                    )
                exempt |= qualifies
    return exempt


def _military_connection(person, period, parameters):
    # 468 NAC 2-003(E) and 8 USC 1613(b)(2). A direct answer supersedes
    # the service proxies for that person, including a negative answer.
    name = "is_snap_alien_military_connected"
    connected = person(name, period)
    simulation = person.simulation
    entered = _entered(person, name, period)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    if entered is True:
        return connected

    served = person("is_veteran", period) | person("is_military", period)
    if not np.any(served):
        return connected
    # The exemption asks for the marriage and not for a shared home. A spouse
    # away but in the same SPM unit still counts in the grant unit, so that
    # couple needs the lookup at home.
    unit = person.spm_unit.reference_entity.members_entity_id
    own_unit = person.marital_unit.min(unit) != person.marital_unit.max(unit)
    at_home = person("ssi_co_resident_spouse_index", period) >= 0
    married = at_home | (own_unit & state_is_married(person, period))
    # The default marital unit can contain unrelated adults and children.
    couple = married & (person.marital_unit.nb_persons() == 2)
    if situation:
        couple &= bool(situation.get("marital_units"))
    spouse_served = couple & (person.marital_unit.sum(served) > served)

    # 8 USC 1613(b)(2) and 1612(a)(2)(C) follow either parent across returns.
    parent_served = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        parent_served |= (parent >= 0) & served[parent] & (unit[parent] == unit)

    # Retain the same-return proxy for unlinked parents. For separate
    # returns a confirmed parent must have just one possible child at home.
    unlinked = ~has_parent_ids(person, period)
    candidate = served & possible_parent(person, period)
    filer = person("is_tax_unit_head_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", period)
    possible_children = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible_children += (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
    confirmed = (
        _entered(person, "is_parent", period)
        & person("is_parent", period)
        & (possible_children == 1)
    )
    for member in household_member_indices(person):
        same_return = filer[member] & (tax_unit[member] == tax_unit)
        sole_child = confirmed[member] & (age[member] - age >= PARENT_AGE_GAP)
        parent_served |= (
            unlinked
            & (member >= 0)
            & candidate[member]
            & (same_return | sole_child)
            & (unit[member] == unit)
        )
    p = parameters(period).gov.usda.snap.eligibility.waiting_period.exceptions.military
    child = (
        person("is_tax_unit_dependent", period)
        & ~person("is_ssi_married", period)
        & (
            (age < p.child_age_threshold)
            | (person("is_full_time_student", period) & (age < p.student_age_threshold))
            | person("is_disabled", period)
        )
    )
    family_connection = served | spouse_served | (child & parent_served)
    return where(entered, connected, family_connection)
