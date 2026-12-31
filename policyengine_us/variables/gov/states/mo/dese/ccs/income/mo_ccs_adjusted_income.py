from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.income.mo_ccs_countable_income import (
    gross_cents,
)


class mo_ccs_adjusted_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri Child Care Subsidy adjusted gross income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MO
    reference = (
        "https://www.sos.mo.gov/CMSImages/AdRules/csr/current/5csr/5c25-200.pdf#page=2",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2026/05/Child%20Care%20Subsidy%20Eligibility%20Policy%20Manual_May%202026.pdf#page=13",
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("mo_ccs_countable_income", period)
        # Medical insurance premiums are the only deduction from monthly gross
        # income (5 CSR 25-200.050(2); Manual sec. 5.7 Deductions from Gross
        # Income). The rule includes premiums paid by household members,
        # whether through pretax payroll deductions or after-tax payments.
        # People may enter premiums in parts, and an entered Part B premium counts.
        premiums = add(
            spm_unit,
            period,
            ["health_insurance_premiums", "pre_tax_health_insurance_premiums"],
        )
        person = spm_unit.members
        parts = premiums_in_parts(person, period, lambda name: person(name, period))
        return max_(countable_income - premiums - spm_unit.sum(parts), 0)


def premiums_in_parts(person, period, amount):
    """Premiums of people who enter them in parts instead of as one total.

    `amount` reads one entry for each person: a month's dollars for the
    monthly income, a year's cents for the fee chart.
    """
    # The other premiums are a part of the premiums without Medicare Part B,
    # so the higher of the two counts, once.
    insurance = max_(
        amount("health_insurance_premiums_without_medicare_part_b"),
        amount("other_health_insurance_premiums"),
    )
    part_b = amount("medicare_part_b_premiums_reported")
    parts = max_(insurance, 0) + max_(part_b, 0)
    # A person's own total replaces that person's parts.
    no_total = amount("health_insurance_premiums") == 0
    # The regulation is in effect since August 30, 2017.
    return parts * (no_total & (period.start >= (2017, 9, 1)))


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
                value is not None and to_period(str(key)) in (period, period.this_year)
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

    def person_cents(name):
        amount = person(name, period.this_year).astype(np.float64)
        return np.rint(amount * 100)

    def yearly_cents(name):
        return spm_unit.sum(person_cents(name))

    gross = gross_cents(spm_unit, period, parameters)
    gross = entered_monthly_total(spm_unit, "mo_ccs_countable_income", period, gross)
    net = (
        gross
        - yearly_cents("health_insurance_premiums")
        - yearly_cents("pre_tax_health_insurance_premiums")
        - spm_unit.sum(premiums_in_parts(person, period, person_cents))
    )
    adjusted = entered_monthly_total(spm_unit, "mo_ccs_adjusted_income", period, net)
    return max_(adjusted, 0), (gross / (100 * MONTHS_IN_YEAR)).astype(np.float32)
