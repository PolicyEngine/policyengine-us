from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_caretaker import (
    _own_child_by_count,
)


class ne_adc_countable_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Cash assets counted for Nebraska ADC"
    documentation = (
        "Count unit members' cash and savings deemed from undocumented or "
        "sanctioned parents. Exclude an identified adult dependent's own "
        "accounts outside the unit unless they are a parent or caretaker. "
        "From 2023 on, exclude the own accounts of a grown child too if a "
        "parent's own_children_in_household covers everybody at home at least "
        "12 years younger. "
        "An entered SPM unit total counts in full. Enter the monthly countable "
        "cash directly when ownership or availability is unclear."
    )
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=7"
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_cash_assets", period.this_year)

    def formula_2015_07_01(spm_unit, period, parameters):
        return _countable_cash(spm_unit, period)


def _entered_units(spm_unit, name, period):
    # Core fills omitted units with zero when another unit supplies an input.
    # Only the original situation distinguishes these rows from entered zeros.
    sim = spm_unit.simulation
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    units = (situation or {}).get("spm_units", {})
    entered = []
    for unit in units.values():
        value = unit.get(name)
        if isinstance(value, dict):
            value = value.get(
                str(period),
                value.get(period.start.year, value.get(str(period.start.year))),
            )
        entered.append(value is not None)
    # Dataset and array inputs supply the entire vector.
    if not any(entered):
        return np.ones(spm_unit.count, dtype=bool)
    return np.resize(entered, spm_unit.count)


def _countable_cash(spm_unit, period):
    year = period.this_year
    name = "spm_unit_cash_assets"
    supplied = has_input_for_period(spm_unit.simulation, name, year)
    if supplied:
        entered = _entered_units(spm_unit, name, year)
        total = spm_unit(name, year)
        # An entry made after the situation was built isn't in it.
        entered = entered | (total > 0)
        if entered.all():
            return total

    person = spm_unit.members
    # 468 NAC 2-008.05. Keep deemed parents and ambiguous adults: somebody left
    # out for immigration status can be the parent, so for them only a parent id
    # or a parent's full count of own children shows a grown child.
    linked = (person("co_resident_parent_1_index", year) >= 0) | (
        person("co_resident_parent_2_index", year) >= 0
    )
    excluded = (
        person("is_adult", year)
        & (
            linked
            | (
                person("is_tax_unit_dependent", year)
                & person("is_citizen_or_legal_immigrant", year)
            )
        )
        & ~person("ne_adc_unit_member", period)
        & ~person("is_parent", year)
        & ~person("ne_adc_caretaker", year)
    )
    excluded = excluded | grown_child_outside_unit(person, period)
    # Recover each account's cents before any addition in double precision.
    bank = np.rint(person("bank_account_assets", year).astype(np.float64) * 100)
    stock = np.rint(person("stock_assets", year).astype(np.float64) * 100)
    bonds = np.rint(person("bond_assets", year).astype(np.float64) * 100)
    calculated = spm_unit.sum(where(excluded, 0, bank + stock + bonds)) / 100
    return where(entered, total, calculated) if supplied else calculated


def grown_child_outside_unit(person, period):
    """Whether a parent's count shows a grown child who isn't in the grant unit.

    468 NAC 2-007.10: a dependent child is at most 18, in secondary school. A
    grown child who is a parent or a caretaker themselves can be in the unit.
    """
    if period.start < (2023, 1, 1):
        # The count applies from 2023 on, as in ne_adc_caretaker.
        return person.filled_array(False)
    year = period.this_year
    return (
        (person("age_in_month", period) >= 18)
        & _own_child_by_count(person, year)
        & ~person("ne_adc_unit_member", period)
        & ~person("is_parent", year)
        & ~person("ne_adc_caretaker", year)
    )
