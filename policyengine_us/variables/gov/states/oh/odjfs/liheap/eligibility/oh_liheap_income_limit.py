from policyengine_us.model_api import *
from policyengine_us.tools.general import (
    any_entered,
    has_input_for_period,
    has_input_or_carry_over,
)
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

# The season ends on May 31 (2022-2023 Guidelines, E-1, page 5).
SEASON_MONTHS = 5


def own_entry(population, name, period):
    """Who has an entry of their own, and whose shows receipt in the period.

    Somebody with entries for other months only shows none in this month.
    """
    simulation = population.simulation
    received = population(name, period) > 0
    if not any_entered(simulation, [name]):
        return population.filled_array(False), received
    entries = entered_values(population, name, period)
    if entries is None:
        # Arrays cover everybody.
        entered = has_input_for_period(simulation, name, period)
        return population.filled_array(entered), received
    if name.startswith("receives_"):
        # Beside another home's yearly answer, Core can carry January's over to
        # the later months. So read the answer itself.
        received = np.array([str(entry).lower() in ("true", "1") for entry in entries])
    entered = np.array([entry is not None for entry in entries])
    received = received & entered
    if period.unit == MONTH:
        for month in period.this_year.get_subperiods(MONTH):
            others = entered_values(population, name, month)
            entered = entered | np.array([entry is not None for entry in others])
    return entered, received


def left_blank(spm_unit, month, prefix=""):
    """Homes without an entry for a calculated variable that another home enters.

    Core stores zero or false for them instead of calculating it. What the
    model then works out for such a home can be wrong.
    """
    simulation = spm_unit.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    # No entry reaches this month.
    later = month.offset(100, "year")
    blank = spm_unit.filled_array(False)
    for population in simulation.populations.values():
        rows = situation.get(population.entity.plural) or {}
        names = {name for row in rows.values() for name in row or ()} - {"members"}
        for name in names:
            # Core carries a plain input over to later years, and no calculated one.
            stored = PRE_RESPONSE_INPUTS.get(name, name)
            plain = has_input_or_carry_over(simulation, stored, later)
            if plain or not name.startswith(prefix):
                continue
            entries = entered_values(population, name, month)
            if entries is None:
                continue
            entered = np.array([entry is not None for entry in entries])
            if not population.entity.is_person:
                entered = population.project(entered)
            blank = blank | (entered.any() & ~spm_unit.any(entered))
    return blank


def receives_in(spm_unit, month):
    """Whether somebody receives SNAP, TANF or countable SSI in the month.

    The home's own entry decides: first its answer for the month, then its
    amount for the month, then its amount for the year. Without one the model
    works out the aid, unless another home's entry stops it. A yearly entry
    counts for each month.
    """
    person = spm_unit.members
    year = month.this_year
    known = ~left_blank(spm_unit, month)

    def receipt(population, entries, calculated):
        for name, period in reversed(entries):
            entered, received = own_entry(population, name, period)
            calculated = where(entered, received, calculated)
        return calculated

    snap = receipt(
        spm_unit,
        [("receives_snap", month), ("snap", month)],
        known & (spm_unit("snap", month) > 0),
    )
    # Ohio Works First is Ohio's TANF cash. tanf adds up the year.
    tanf = receipt(
        spm_unit,
        [("receives_tanf", month), ("oh_owf", month), ("tanf", year)],
        known & (spm_unit("tanf", year) > 0) & (spm_unit("oh_owf", month) > 0),
    )
    ssi = receipt(
        person,
        [("receives_ssi", month), ("ssi", month)],
        spm_unit.project(known) & (person("ssi", month) > 0),
    )
    # 42 U.S.C. 8624(i) leaves out SSI that is reduced in a medical facility or
    # by one third in another person's household, and a child's SSI beside a
    # parent. A child with a blank parent ID is assumed to live with a parent.
    living = person("ssi_federal_living_arrangement", month)
    full_rate = (living == living.possible_values.OWN_HOUSEHOLD) & spm_unit.project(
        ~left_blank(spm_unit, month, "ssi_")
    )
    first, second = co_resident_parent_indices(person, month)
    one_blank = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    # Another household's is_child input can mask the age test for this child.
    with_parent = (each_age_in_month(person, month) < 18) & (
        one_blank | (first >= 0) | (second >= 0)
    )
    return snap | tanf | spm_unit.any(ssi & full_rate & ~with_parent)


def receives_all_season(spm_unit, period):
    """Whether the home receives the aid of 42 U.S.C. 8624(b)(2)(A) all season.

    The law is about households that "are receiving" it, so the month of the
    application counts. That month isn't an entry. The model assumes that the
    home applies between January and May. With aid in each of these months it
    receives aid whenever it applies. With aid in some of them only, the
    entries can't tell, and the ceiling of (B) stays. The veterans' pension is
    a yearly answer.
    """
    receives = spm_unit.any(spm_unit.members("receives_veterans_pension", period))
    months = [
        receives_in(spm_unit, period.first_month.offset(number, "month"))
        for number in range(SEASON_MONTHS)
    ]
    return receives | np.all(months, axis=0)


class oh_liheap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Ohio HEAP annual income limit"
    defined_for = StateCode.OH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/8624#b_2",
        "https://uscode.house.gov/us/usc/t42/s8624/#b-2-B",
        "https://www.law.cornell.edu/uscode/text/42/8624#i",
        # Section E-1: the season ends on May 31.
        "https://irp.cdn-website.com/aa88b0b1/files/uploaded/2022-24%20ATTACHMENT%202022-2023%20EAP%20Guidelines%20%281%29.pdf#page=5",
        "https://aaa9.org/wp-content/uploads/2023/11/2023-2024-HEAP-News-Release-AAA9_Kathy-Dennis.pdf#page=1",
        "https://irp.cdn-website.com/aa88b0b1/files/uploaded/2022-24%20ATTACHMENT%202022-2023%20EAP%20Guidelines%20%281%29.pdf#page=7",
        "https://clevelandohio.gov/sites/clevelandohio/files/aging/2024-2025_HEAP_application_B_W_1.pdf#page=1",
        "https://www.clevelandohio.gov/sites/clevelandohio/files/aging/Home%20repair%20Applications/2025-2026_HEAP_application_B_W.pdf#page=1",
        "https://www.lccaa.net/wp-content/uploads/2026/07/2026-2027-EAP-Application-7-2026.pdf#page=1",
        # 2026-2027 Guidelines, section E-2.2.
        # PDF pages 7-8
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=7",
        "https://occ.ohio.gov/sites/default/files/2026-08/OCC-Home-Energy-Assistance-Program-HEAP_0.pdf#page=1",
        # HHS 60% SMI tables, Ohio row for sizes 7-12 and footnotes.
        # PDF pages 5-6
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM%202024-02_Att4SMITable.pdf#page=5",
        # PDF pages 5-6
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM2025-02_SMIStateTable_Att4.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.liheap.eligibility
        size = spm_unit("oh_liheap_household_size", period)
        state_group = spm_unit.household("state_group_str", period)
        state = spm_unit.household("state_code_str", period)
        guideline = fpg(
            max_(size, 1),
            state_group,
            period,
            parameters,
            year_lag=p.fpg_year_lag,
        )
        # Ohio prints 175% FPG for every size in 2022-23 and 2023-24.
        fpg_limit = np.floor(guideline * p.fpg_rate)
        if period.start.year in (2023, 2024):
            # 42 U.S.C. 8624(b)(2)(B) caps the printed limits at the
            # greater of 150% FPG and 60% of the same fiscal year's SMI.
            federal = parameters(period).gov.hhs.liheap
            smi_limit = liheap_smi_limit(
                size, state, federal.smi_limit, period, parameters
            )
            ceiling = max_(guideline * federal.fpg_limit, smi_limit)
            # 42 U.S.C. 8624(b)(2)(A): the ceiling of (B) doesn't bind a
            # household in which somebody receives SSI, TANF, SNAP or a
            # needs-based veterans' pension.
            receives = receives_all_season(spm_unit, period)
            limit = where(receives, fpg_limit, min_(fpg_limit, ceiling))
            return where(size > 0, limit, 0)
        # Larger units use 60% of SMI for the federal fiscal year that starts in
        # the program season (smi_year_lag of zero): printed in the 2026-27
        # Guidelines and inferred from the federal cap for 2024-25 and 2025-26.
        smi_date = period.start.offset(-int(p.smi_year_lag), "year")
        # The HHS floor order reproduces every HHS FFY2025 and FFY2026 amount
        # and the five 2026-27 Guidelines limits for sizes 8 to 12.
        smi_limit = liheap_smi_limit(size, state, p.smi_rate, smi_date, parameters)
        limit = where(size <= p.maximum_fpg_household_size, fpg_limit, smi_limit)
        return where(size > 0, limit, 0)
