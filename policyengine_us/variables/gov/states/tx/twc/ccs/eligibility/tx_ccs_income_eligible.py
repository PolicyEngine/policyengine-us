from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_countable_income import (
    ccs_counted_members,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_size import (
    ccs_monthly_smi,
)


def is_within_limit(monthly_income, monthly_limit):
    # Income is a sum of 32-bit amounts, which can end a hair above the limit.
    # Compare whole cents.
    income_in_cents = np.rint(monthly_income.astype(np.float64) * 100)
    return income_in_cents <= np.rint(monthly_limit * 100)


class tx_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS income eligible"
    definition_period = MONTH
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=24",
        "https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/15-26-twc.pdf#page=2",
        # WD Letter 20-19, attachment 1 (BCY 2020 monthly column).
        "https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/20-19-att-1-twc.pdf#page=1",
        # Printed limits by contract year, October 2020 to September 2026.
        "https://web.archive.org/web/20201020200458/https://www.twc.texas.gov/files/policy_letters/attachments/22-20-att-1-twc.pdf#page=1",
        "https://web.archive.org/web/20240908162921/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/17-21-att-1-twc.pdf#page=1",
        "https://web.archive.org/web/20240222103310/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/20-22-att1-twc.pdf#page=1",
        "https://web.archive.org/web/20240908021203/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/wd-24-23-att1-twc.pdf#page=2",
        "https://www.twc.texas.gov/sites/default/files/ccel/docs/bcy25-income-limits-twc.pdf#page=1",
        "https://www.twc.texas.gov/sites/default/files/ccel/docs/bcy-26-income-eligibility-and-maximum-psoc-twc.pdf#page=1",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        monthly_smi = ccs_monthly_smi(spm_unit, period, parameters)
        return is_within_limit(monthly_income, monthly_smi * p.smi_rate)

    def formula_2019_10(spm_unit, period, parameters):
        # Only the two- and seven-person rows have confirmed monthly amounts.
        p = parameters(period).gov.states.tx.twc.ccs.income
        size = spm_unit("tx_ccs_family_size", period)
        limit = ccs_monthly_smi(spm_unit, period, parameters) * p.smi_rate
        printed = (size == 2) | (size == 7)
        return is_within_limit(
            spm_unit("tx_ccs_countable_income", period),
            where(printed, np.floor(limit + 0.5), limit),
        )

    def formula_2020_10(spm_unit, period, parameters):
        # TWC prints the 85 percent limit to the nearest dollar, and the Boards
        # must use the printed table (WD Letter 24-23, p. 2).
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        monthly_smi = ccs_monthly_smi(spm_unit, period, parameters)
        # Beyond row 15 use 40 TAC 809.41(a)(3)(A)(i) and 45 CFR 96.85(b).
        size = spm_unit("tx_ccs_family_size", period)
        limit = monthly_smi * p.smi_rate
        printed_limit = where(size <= 15, np.floor(limit + 0.5), limit)
        return is_within_limit(monthly_income, printed_limit)

    def formula_2026_10(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        size = max_(spm_unit("tx_ccs_family_size", period), 1)
        state = spm_unit.household("state_code_str", period)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        published_limit = p.published_monthly_income_limit.calc(size)
        formula_result = monthly_income <= monthly_smi * p.smi_rate
        if not np.any(published_limit > 0):
            return formula_result
        annual_cents = _annual_income_cents(spm_unit, period, p, monthly_income)
        return where(
            published_limit > 0,
            annual_cents <= published_limit * MONTHS_IN_YEAR * 100,
            formula_result,
        )


def _cents(amount):
    # Recover a cent amount only if it round-trips to the stored value.
    # Keep genuine fractions of a cent, including any positive excess.
    cents = amount.astype(np.float64) * 100
    nearest = np.rint(cents)
    return where((nearest / 100).astype(amount.dtype) == amount, nearest, cents)


def _monthly_input_rows(entity, name, period, plural):
    simulation = entity.simulation
    if not has_input_for_period(simulation, name, period):
        return entity.filled_array(False)
    # Core fills omitted rows with zero when another unit supplies a value.
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(plural, {})
    if rows and entity.count % len(rows) == 0:
        supplied = []
        for row in rows.values():
            value = row.get(name)
            if isinstance(value, dict):
                value = value.get(str(period), value.get(period))
            supplied.append(value is not None)
        if any(supplied):
            return np.tile(supplied, entity.count // len(rows))
    # A directly supplied array specifies every row.
    return entity.filled_array(True)


def _annual_income_cents(spm_unit, period, p, monthly_income):
    entered = _monthly_input_rows(
        spm_unit, "tx_ccs_countable_income", period, "spm_units"
    )
    direct = _cents(monthly_income) * MONTHS_IN_YEAR
    if np.all(entered):
        return direct
    person = spm_unit.members
    total = np.zeros(person.count, dtype=np.float64)
    for source in p.sources:
        if source == "tx_ccs_recurring_workers_compensation":
            total += _cents(person(source, period)) * MONTHS_IN_YEAR
        else:
            annual = _cents(person(source, period.this_year))
            monthly = _monthly_input_rows(person, source, period, "people")
            if np.any(monthly):
                annual = where(
                    monthly, _cents(person(source, period)) * MONTHS_IN_YEAR, annual
                )
            total += annual
    counted = ccs_counted_members(person, period, p)
    return where(entered, direct, spm_unit.sum(where(counted, total, 0)))
