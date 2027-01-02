from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    monthly_income,
    monthly_fpg,
    outside_adults,
    income_period,
    reported,
)


class de_poc_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware Purchase of Care family copayment"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=29",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/PurchaseofCareProviderHandbook_FINAL1_25_2023.pdf#page=104",
        "https://web.archive.org/web/20260614012446/https://dhss.delaware.gov/dss/childcr/",
    )

    def formula(spm_unit, period, parameters):
        return _current_fee(spm_unit, period, parameters)

    def formula_2026_10_01(spm_unit, period, parameters):
        fee = _current_fee(spm_unit, period, parameters)
        ongoing = spm_unit("de_poc_enrolled", period) & ~spm_unit(
            "de_poc_at_redetermination", period
        )
        if not np.any(ongoing):
            return fee

        # DSSM 11004.11(4) caps increases at the initial fee. Look back
        # only at reported stages, never at cached or inferred months.
        simulation = spm_unit.simulation

        def reported_months(name):
            holder = simulation.get_holder(name)
            return set(holder.get_input_periods(simulation.branch_name))

        enrollment = reported_months("de_poc_enrolled")
        renewals = reported_months("de_poc_at_redetermination")
        supplied = reported_months("de_poc_copay")
        for month in sorted(enrollment | renewals, reverse=True):
            if month.unit != MONTH or month.start >= period.start:
                continue
            start = np.zeros_like(ongoing)
            if month in enrollment:
                start |= reported(spm_unit, "de_poc_enrolled", month) & ~spm_unit(
                    "de_poc_enrolled", month
                )
            if month in renewals:
                start |= spm_unit("de_poc_at_redetermination", month)
            latest = ongoing & start
            if not np.any(latest):
                continue
            # Even an unknown starting fee ends the previous authorization.
            ongoing = ongoing & ~start
            if month in supplied:
                entered = reported(spm_unit, "de_poc_copay", month)
                initial = spm_unit("de_poc_copay", month)
                fee = where(latest & entered, min_(fee, initial), fee)
                latest &= ~entered
            # Before the first modeled year only an entered fee is known.
            # Never ask for that month's income parameters.
            if month.start.year >= FIRST_MODELED_YEAR and np.any(latest):
                income, known = _starting_income(spm_unit, month, parameters)
                initial = _current_fee(spm_unit, month, parameters, income)
                fee = where(latest & known, min_(fee, initial), fee)
            if not np.any(ongoing):
                break
        # Without an observed application or renewal, retain the current fee.
        return fee


def _starting_income(spm_unit, month, parameters):
    """Each family's countable income in a starting month, and whether it is known."""
    name = "de_poc_countable_income"
    sources = parameters(month).gov.states.de.dss.poc.income.countable_income.sources
    income = spm_unit(name, month)
    known = reported(spm_unit, name, month)
    if np.any(known) and not np.all(known):
        # Once one family enters this amount, Core reads zero for the others.
        # Add up the income sources of a family that did not enter it.
        income = where(known, income, monthly_income(spm_unit, month, parameters))
    known = known | (income != 0)
    if np.all(known):
        return income, known
    # Distinguish entered zero earnings from an empty income history.
    person = spm_unit.members
    for source in sources:
        when = income_period(person, source, month)
        known |= spm_unit.any(reported(person, source, when))
    return income, known


def _current_fee(spm_unit, period, parameters, countable_income=None):
    p = parameters(period).gov.states.de.dss.poc.copay
    if countable_income is None:
        countable_income = spm_unit("de_poc_countable_income", period)
    income = parameters(period).gov.states.de.dss.poc.income
    excluded = outside_adults(spm_unit, period, income.countable_income)
    fpg = monthly_fpg(spm_unit, period, parameters, excluded)
    fpl_ratio = where(fpg > 0, countable_income / fpg, 0)
    # DSSM 11004.7(2)(C) waives the family's copayment.
    dfs_waiver = spm_unit.any(
        spm_unit.members("de_poc_has_active_dfs_referral", period)
    )
    waived = dfs_waiver | (fpl_ratio <= p.waiver_fpl_rate)
    return where(waived, 0, countable_income * p.rate)
