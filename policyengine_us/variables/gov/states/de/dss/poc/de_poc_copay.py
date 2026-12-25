from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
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
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/PurchaseofCareProviderHandbook_FINAL1_25_2023.pdf#page=104",
        "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11004.shtml",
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
                initial = spm_unit("de_poc_copay", month)
            else:
                latest &= _known_income(spm_unit, month, parameters)
                initial = _current_fee(spm_unit, month, parameters)
            fee = where(latest, min_(fee, initial), fee)
            if not np.any(ongoing):
                break
        # Without an observed application or renewal, retain the current fee.
        return fee


def _known_income(spm_unit, month, parameters):
    name = "de_poc_countable_income"
    known = reported(spm_unit, name, month) | (spm_unit(name, month) != 0)
    if np.all(known):
        return known
    # Distinguish entered zero earnings from an empty income history.
    person = spm_unit.members
    income = parameters(month).gov.states.de.dss.poc.income
    for source in income.countable_income.sources:
        when = income_period(person, source, month)
        known |= spm_unit.any(reported(person, source, when))
    return known


def _current_fee(spm_unit, period, parameters):
    p = parameters(period).gov.states.de.dss.poc.copay
    countable_income = spm_unit("de_poc_countable_income", period)
    fpg = spm_unit("spm_unit_fpg", period)
    fpl_ratio = where(fpg > 0, countable_income / fpg, 0)
    return where(fpl_ratio <= p.waiver_fpl_rate, 0, countable_income * p.rate)
