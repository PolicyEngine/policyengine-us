from policyengine_us.model_api import *


class mo_ccs_adjusted_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri Child Care Subsidy adjusted gross income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MO
    reference = (
        "https://www.sos.mo.gov/CMSImages/AdRules/csr/current/5csr/5c25-200.pdf#page=2"
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("mo_ccs_countable_income", period)
        # Medical insurance premiums are the only deduction from monthly gross
        # income (5 CSR 25-200.050(2); Manual sec. 5.7 Deductions from Gross
        # Income). The rule includes premiums paid by household members,
        # whether through pretax payroll deductions or after-tax payments.
        premiums = add(
            spm_unit,
            period,
            ["health_insurance_premiums", "pre_tax_health_insurance_premiums"],
        )
        return max_(countable_income - premiums, 0)


def entered_monthly_total(spm_unit, name, period, fallback):
    """Use entered totals only for the units that supplied them."""
    simulation = spm_unit.simulation
    holder = simulation.get_holder(name)
    if period not in holder.get_input_periods(simulation.branch_name):
        return fallback
    total = spm_unit(name, period)
    annual_cents = np.rint(total.astype(np.float64) * 100) * MONTHS_IN_YEAR
    # Core fills omitted units with zero. An explicit zero still overrides
    # the sources, while a dataset or set_input array covers every unit.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("spm_units", {})
    if not rows or any(
        month == period for _, month in getattr(holder, "_ltss_set_inputs", ())
    ):
        return annual_cents
    supplied = []
    for row in rows.values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = any(
                str(key) in (str(period), str(period.this_year)) and value is not None
                for key, value in entry.items()
            )
        else:
            entry = entry is not None
        supplied.append(entry)
    return where(
        np.resize(supplied, spm_unit.count) | (total != 0), annual_cents, fallback
    )


def chart_income(spm_unit, period, parameters):
    """Annual adjusted cents and monthly gross income for the fee floor."""
    person = spm_unit.members
    sources = parameters(period).gov.states.mo.dese.ccs.income.countable_income.sources

    def yearly_cents(name):
        amount = person(name, period.this_year).astype(np.float64)
        return spm_unit.sum(np.rint(amount * 100))

    gross = np.zeros(spm_unit.count, dtype=np.float64)
    for source in sources:
        gross += yearly_cents(source)
    gross = entered_monthly_total(spm_unit, "mo_ccs_countable_income", period, gross)
    net = (
        gross
        - yearly_cents("health_insurance_premiums")
        - yearly_cents("pre_tax_health_insurance_premiums")
    )
    adjusted = entered_monthly_total(spm_unit, "mo_ccs_adjusted_income", period, net)
    return max_(adjusted, 0), (gross / (100 * MONTHS_IN_YEAR)).astype(np.float32)
