from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.sd.dss.cca.income.sd_cca_countable_income import (
    excluded_minor,
)


def annual_cents(person, source, year):
    amount = person(source, year).astype(np.float64)
    cents = np.rint(amount * 100)
    # From $131,072, neighboring cents can have the same stored float32.
    # Select the lowest cent that rounds to that value.
    previous = ((cents - 1) / 100).astype(np.float32)
    return cents - (previous == amount)


def income_within_limit(spm_unit, period, p, annual_limit):
    for name in ("sd_cca_countable_income", "sd_cca_gross_income"):
        holder = spm_unit.get_holder(name)
        if period in holder.get_input_periods(spm_unit.simulation.branch_name):
            monthly_limit = annual_limit.astype(np.float32) / MONTHS_IN_YEAR
            return spm_unit("sd_cca_countable_income", period) <= monthly_limit

    person = spm_unit.members
    year = period.this_year
    excluded = excluded_minor(person, period, p)
    earned = 0
    other = -annual_cents(person, "child_support_expense", year)
    for source in p.sources:
        cents = annual_cents(person, source, year)
        if source in ("employment_income", "sd_cca_self_employment_income"):
            earned = earned + cents
        else:
            other = other + cents
    counted = spm_unit.sum(where(excluded, 0, earned))
    # Keep the fractional cents from the disregard. Both sides are whole
    # hundredths of a cent, including when the SMI ceiling splits a cent.
    disregard_percent = np.rint(p.earned_income_disregard * 100)
    adjusted = (counted + spm_unit.sum(other)) * 100 - max_(
        counted, 0
    ) * disregard_percent
    return adjusted <= np.rint(annual_limit * 10_000)


def income_eligible(spm_unit, period, parameters, smi_period):
    p = parameters(period).gov.states.sd.dss.cca.income
    size = spm_unit("spm_unit_size", period.this_year).astype(np.float64)
    state = spm_unit.household("state_code_str", period.this_year)
    smi_limit = smi(size, state, smi_period, parameters) * p.smi_limit
    fpg_limit = spm_unit("sd_cca_fpg", period).astype(np.float64) * p.fpl_limit
    continuing = spm_unit("is_sd_cca_enrolled", period) | spm_unit(
        "sd_cca_at_redetermination", period
    )
    limit = where(continuing, smi_limit, min_(fpg_limit, smi_limit))
    return income_within_limit(spm_unit, period, p, limit)


class sd_cca_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota CCA income eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Rules/Rule/67:47:01:05.html?all=true",
        # PDF pages 16 and 52.
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=16",
    )

    def formula(spm_unit, period, parameters):
        return income_eligible(spm_unit, period, parameters, period.this_year)

    def formula_2026_10_01(spm_unit, period, parameters):
        return income_eligible(spm_unit, period, parameters, period)
