from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.id.tafi.income.id_tafi_countable_earned_income import (
    _countable_earned_income_f64,
    _recover_monthly_f64,
    _sum_sources_for_unit_f64,
)


def _countable_unearned_f64(spm_unit, period, parameters):
    # Read intermediate unearned variables unconditionally so Core records
    # branch dependencies and honors reforms/abolitions/neutralization.
    unit_unearned = spm_unit("id_tafi_countable_unearned_income", period)
    system = spm_unit.simulation.tax_benefit_system
    if has_input_for_period(
        spm_unit.simulation, "id_tafi_countable_unearned_income", period
    ) or reform_changed_variable(system, "id_tafi_countable_unearned_income", period):
        return _recover_monthly_f64(
            unit_unearned, spm_unit, "id_tafi_countable_unearned_income", period
        )

    person = spm_unit.members
    person_unearned = person("tanf_gross_unearned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_unearned_income", period
    ) or reform_changed_variable(system, "tanf_gross_unearned_income", period):
        return spm_unit.sum(
            _recover_monthly_f64(
                person_unearned, person, "tanf_gross_unearned_income", period
            )
        )

    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    return _sum_sources_for_unit_f64(spm_unit, period, parameters, sources)


def _countable_earned_f64(spm_unit, period, parameters):
    # Read id_tafi_countable_earned_income unconditionally so Core records the
    # dependency for branch invalidation and honors reforms/abolitions.
    unit_earned = spm_unit("id_tafi_countable_earned_income", period)
    system = spm_unit.simulation.tax_benefit_system
    if has_input_for_period(
        spm_unit.simulation, "id_tafi_countable_earned_income", period
    ) or reform_changed_variable(system, "id_tafi_countable_earned_income", period):
        return _recover_monthly_f64(
            unit_earned, spm_unit, "id_tafi_countable_earned_income", period
        )
    return _countable_earned_income_f64(spm_unit, period, parameters)


def _id_tafi_grant_standard_f64(spm_unit, period, parameters):
    p = parameters(period).gov.states.id.tafi
    countable_earned = _countable_earned_f64(spm_unit, period, parameters)
    countable_unearned = _countable_unearned_f64(spm_unit, period, parameters)
    work_incentive = _recover_monthly_f64(
        spm_unit("id_tafi_work_incentive_amount", period),
        spm_unit,
        "id_tafi_work_incentive_amount",
        period,
    )
    max_grant = float(p.maximum_grant)

    # With earned: work_incentive - earned; Without: maximum_grant
    base = where(
        countable_earned > 0,
        work_incentive - countable_earned,
        max_grant,
    )
    # Round only at 1e-11 to cancel float64 /12 binary residue without rounding
    # genuine sub-dollar uprated fractional cents (e.g. $9.999999568) upward.
    return np.round(max_(base - countable_unearned, 0.0), 11)


class id_tafi_grant_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI grant standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.249",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.250",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.252",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        return _id_tafi_grant_standard_f64(spm_unit, period, parameters)
