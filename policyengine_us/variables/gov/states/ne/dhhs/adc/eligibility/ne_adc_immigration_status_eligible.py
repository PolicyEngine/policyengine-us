from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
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


class ne_adc_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person meets Nebraska ADC immigration requirements"
    documentation = (
        "Set this directly for a person who qualifies under an immigration "
        "exception that the available immigration inputs do not capture. "
        "For a known military determination set is_snap_alien_military_connected "
        "directly. Otherwise supply service, marital units and parent IDs."
    )
    definition_period = YEAR
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=1",
        "https://uscode.house.gov/us/usc/t8/s1613/#b",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=160",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        is_permanent_resident = (
            status == status.possible_values.LEGAL_PERMANENT_RESIDENT
        )
        years_in_status = person("years_since_us_entry", period)
        wait = parameters(period).gov.hhs.tanf.five_year_bar_years
        # The credited quarters follow the same federal rule as the SNAP input.
        quarters = person("snap_alien_qualifying_quarters", period)
        passes_permanent_resident_test = (years_in_status >= wait) | (quarters >= 40)
        # Both monthly ADC tests apply this annual screen from July 2015.
        if np.any(is_permanent_resident & ~passes_permanent_resident_test):
            passes_permanent_resident_test |= _former_refugee_or_asylee(
                person, period
            ) | _military_connection(person, period, parameters)
        return person("is_citizen_or_legal_immigrant", period) & (
            ~is_permanent_resident | passes_permanent_resident_test
        )


def _former_refugee_or_asylee(person, period):
    # 468 NAC 2-003(B)(ii). As in Virginia TANF, inspect supplied years only.
    exempt = person("ne_adc_lpr_former_refugee_or_asylee", period).copy()
    simulation = person.simulation
    for name in ("immigration_status", "immigration_status_str"):
        holder = simulation.get_holder(name)
        for prior in holder.get_input_periods(simulation.branch_name):
            if prior.start < period.start:
                original = person("immigration_status", prior)
                statuses = original.possible_values
                exempt |= (original == statuses.REFUGEE) | (original == statuses.ASYLEE)
    return exempt


def _military_connection(person, period, parameters):
    # 468 NAC 2-003(E) and 8 USC 1613(b)(2). A direct answer supersedes
    # the service proxies for that person, including a negative answer.
    name = "is_snap_alien_military_connected"
    connected = person(name, period)
    simulation = person.simulation
    supplied = has_input_for_period(simulation, name, period)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    if supplied:
        # Core fills omitted rows with false when another family answers.
        people = (situation or {}).get("people", {})
        entered = []
        for inputs in people.values():
            value = inputs.get(name)
            if isinstance(value, dict):
                value = value.get(str(period), value.get(period.start.year))
            entered.append(value is not None)
        # A complete array supplied outside a situation applies to all rows.
        if not any(entered) or person.count % len(entered):
            return connected
        entered = np.tile(entered, person.count // len(entered))

    served = person("is_veteran", period) | person("is_military", period)
    if not np.any(served):
        return connected
    # The default marital unit can contain unrelated adults and children.
    # Another family's answer blanks is_ssi_married, but not the lookup at home.
    at_home = person("ssi_co_resident_spouse_index", period) >= 0
    married = at_home | person("is_ssi_married", period)
    couple = married & (person.marital_unit.nb_persons() == 2)
    if situation:
        couple &= bool(situation.get("marital_units"))
    # The exemption asks for the marriage and not for a shared home.
    spouse_served = couple & (person.marital_unit.sum(served) > served)

    # SNAP's dependent route requires a serving filer on the return.
    # A default return may span homes. Only use a local parent in the
    # same tax unit, and never infer a different parent over a known link.
    filer = served & person("is_tax_unit_head_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    parent_served = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        parent_served |= (parent >= 0) & filer[parent] & (tax_unit[parent] == tax_unit)
    unlinked = ~has_parent_ids(person, period)
    candidate = filer & possible_parent(person, period)
    unit = person.spm_unit.reference_entity.members_entity_id
    for member in household_member_indices(person):
        parent_served |= (
            unlinked
            & (member >= 0)
            & candidate[member]
            & (tax_unit[member] == tax_unit)
            & (unit[member] == unit)
        )
    p = parameters(period).gov.usda.snap.eligibility.waiting_period.exceptions.military
    age = person("age", period)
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
    if supplied:
        return where(entered, connected, family_connection)
    return connected & family_connection
