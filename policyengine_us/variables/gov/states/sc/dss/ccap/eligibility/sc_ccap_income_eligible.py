from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.sc.dss.ccap.sc_ccap_countable_income import (
    person_annual_cents,
)
from policyengine_us.variables.gov.states.sc.dss.ccap.eligibility.sc_ccap_protective_category import (
    SCCCAPProtectiveCategory,
)


def protective_category(spm_unit, period):
    year = period.this_year
    protective = spm_unit.any(
        spm_unit.members("receives_or_needs_protective_services", year)
    )
    category = spm_unit("sc_ccap_protective_category", year)
    exempt = protective & (category == SCCCAPProtectiveCategory.NO_INCOME_TEST)
    tested = protective & (category == SCCCAPProtectiveCategory.INCOME_TESTED)
    return protective, exempt, tested


def family_annual_cents(spm_unit, period, parameters):
    name = "sc_ccap_countable_income"
    simulation = spm_unit.simulation
    supplied = simulation._get_recorded_input_array(name, period)
    if supplied is not None:
        cents = np.rint(supplied.astype(np.float64) * 100) * MONTHS_IN_YEAR
        # Core fills omitted units with zero. Distinguish them from explicit
        # zeros in situations, including YAML tests and repeated axes.
        situation = (
            simulation.situation_input
            or getattr(simulation, "_ltss_builder_input", None)
            or {}
        )
        units = situation.get("spm_units", {})
        default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
            simulation, "default_input_period", None
        )

        def entered(value):
            dated = value if isinstance(value, dict) else {default: value}
            return any(
                amount is not None and (key is None or to_period(key).contains(period))
                for key, amount in dated.items()
            )

        entries = [entered(unit.get(name)) for unit in units.values()]
        if not any(entries) or all(entries) or spm_unit.count % len(entries):
            return cents
        mask = np.tile(entries, spm_unit.count // len(entries))

    amounts = person_annual_cents(spm_unit.members, period, parameters)
    calculated = max_(spm_unit.sum(amounts), 0)
    return calculated if supplied is None else where(mask, cents, calculated)


class sc_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Carolina CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114",
        "https://scchildcare.org/media/l3mj1s4l/income-guidelines-effective-october12026.pdf#page=1",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=37",
        "https://www.scchildcare.org/media/cr5dc51w/submitted-version-of-the-ccdf-ffy-2025-2027-for-south-carolina-as-of-7-1-24pdf.pdf#page=17",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        state = spm_unit.household("state_code_str", period)
        if period.start.year < 2025:
            size = spm_unit("spm_unit_size", period)
            monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
            return (
                spm_unit("sc_ccap_countable_income", period) <= monthly_smi * p.smi_rate
            )

        size = spm_unit("sc_ccap_family_size", period)
        _, exempt, _ = protective_category(spm_unit, period)
        # DSS publishes whole monthly dollars through September 2026.
        limit = np.floor(
            smi(size, state, period, parameters) * p.smi_rate / MONTHS_IN_YEAR + 0.5
        )
        cents = family_annual_cents(spm_unit, period, parameters)
        return exempt | (cents <= limit * 100 * MONTHS_IN_YEAR)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        size = spm_unit("sc_ccap_family_size", period)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, period, parameters)

        protective, exempt, tested = protective_category(spm_unit, period)
        foster = spm_unit.any(spm_unit.members("is_in_foster_care", period))
        enters = spm_unit("sc_ccap_is_new_applicant", period) & (
            tested | ~(protective | foster)
        )
        rate = where(enters, p.entrance_rate, p.smi_rate)
        # DSS publishes whole-dollar annual limits.
        annual_limit = np.floor(annual_smi * rate + 0.5)
        supplied = spm_unit.simulation._get_recorded_input_array(
            "sc_ccap_countable_income", period
        )
        if supplied is not None:
            cents = np.rint(supplied.astype(np.float64) * 100) * MONTHS_IN_YEAR
        else:
            amounts = person_annual_cents(spm_unit.members, period, parameters)
            cents = max_(spm_unit.sum(amounts), 0)
        return exempt | (cents <= annual_limit * 100)
