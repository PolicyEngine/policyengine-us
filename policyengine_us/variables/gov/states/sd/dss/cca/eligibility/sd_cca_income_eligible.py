from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.sd.dss.cca.income.sd_cca_countable_income import (
    excluded_minor,
)


def stored_cents(amount):
    """Undo float32 storage error only when the nearest cent round-trips."""
    amount = amount.astype(np.float64)
    cents = np.rint(amount * 100)
    return where((cents / 100).astype(np.float32) == amount, cents, amount * 100)


def annual_income(spm_unit, period, p):
    """Return countable and gross income in hundredths of an annual cent."""
    person = spm_unit.members
    year = period.this_year
    excluded = excluded_minor(person, period, p)
    earned = 0
    other = 0
    for source in p.sources:
        cents = stored_cents(person(source, year))
        if source in ("employment_income", "sd_cca_self_employment_income"):
            earned = earned + cents
        else:
            other = other + cents
    counted = spm_unit.sum(where(excluded, 0, earned))
    gross = spm_unit.sum(earned + other)
    # A holder can contain defaults for other families in the same month.
    gross_name = "sd_cca_gross_income"
    supplied = reported(spm_unit, gross_name, period)
    if supplied.any():
        monthly = stored_cents(spm_unit(gross_name, period))
        gross = where(supplied, monthly * MONTHS_IN_YEAR, gross)
    support = stored_cents(person("child_support_expense", year))
    # Preserve fractional cents from the disregard through the limit comparison.
    disregard_percent = np.rint(p.earned_income_disregard * 100)
    adjusted = (gross - spm_unit.sum(excluded * earned + support)) * 100
    adjusted = adjusted - max_(counted, 0) * disregard_percent
    name = "sd_cca_countable_income"
    supplied = reported(spm_unit, name, period)
    if supplied.any():
        monthly = stored_cents(spm_unit(name, period))
        adjusted = where(supplied, monthly * MONTHS_IN_YEAR * 100, adjusted)
    return max_(adjusted, 0), gross * 100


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
    adjusted, _ = annual_income(spm_unit, period, p)
    return adjusted <= np.rint(limit * 10_000)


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
