from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_authorization_date import (
    confirmed_months,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income import (
    own_countable_income,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income_person import (
    applying_parents,
    own_incomes,
)
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class ma_ccfa_total_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Massachusetts Child Care Financial Assistance (CCFA) parent total copay"
    defined_for = StateCode.MA
    unit = USD
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleII/Chapter15D/Section2",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=76",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=2",
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=44",
    )

    def formula(spm_unit, period, parameters):
        fee, _ = monthly_fee(spm_unit, period, parameters)
        # Every reduction during the same authorization lowers the ceiling.
        elapsed = confirmed_months(spm_unit, period)
        for offset in range(1, MONTHS_IN_YEAR):
            continued = elapsed >= offset
            if not np.any(continued):
                break
            previous = period.offset(-offset, MONTH)
            prior, assessed = monthly_fee(spm_unit, previous, parameters)
            if has_input_for_period(
                spm_unit.simulation, "ma_ccfa_total_copay", previous
            ):
                amount, supplied = reported_amount(
                    spm_unit, "ma_ccfa_total_copay", previous
                )
                prior = where(supplied, amount, prior)
                assessed = assessed | supplied
            fee = where(continued & assessed, min_(fee, prior), fee)
        return fee


def monthly_fee(spm_unit, period, parameters):
    """Fee at this month's income, and whether it limits the later months' fees."""
    p = parameters(period).gov.states.ma.eec.ccfa.copay
    # Reported TANF enrollment is the DTA-related-care proxy, as in
    # other state CCDF models; calculated TAFDC eligibility is insufficient.
    exempt = spm_unit("is_tanf_enrolled", period)
    if p.homeless_exemption_in_effect:
        exempt = exempt | spm_unit.household("is_homeless", period.this_year)
    family_fee = add(spm_unit, period, ["ma_ccfa_copay_person"])
    # Section 2(e) uses income before parents pay support. Only a
    # positive net total can be reversed after the zero income floor.
    net_income = own_countable_income(spm_unit, period, parameters)
    person = spm_unit.members
    parent = applying_parents(person, period)
    income_rules = parameters(period).gov.states.ma.eec.ccfa.income.countable_income
    support = spm_unit.sum(parent * add(person, period, income_rules.deductions))
    income = where(net_income > 0, net_income + support, net_income)
    # Individual incomes already include the amounts paid in support. Unless they
    # are entered for the month, they are a yearly average.
    gross = spm_unit.sum(own_incomes(person, period, parameters))
    _, entered = reported_amount(person, "ma_ccfa_countable_income_person", period)
    average = (net_income > 0) & ~spm_unit.any(entered)
    income = where(average, income, max_(income, gross))
    cap_rate = p.maximum_income_share
    # Without positive income the fee chart already charges nothing, so
    # the cap applies only above zero. A fee entered without any income
    # stays as entered.
    capped_fee = where(
        (cap_rate > 0) & (income > 0),
        min_(family_fee, income * cap_rate),
        family_fee,
    )
    # A month sets a limit if the fee is waived, if the income calls for none or
    # if a child has one. Core stores zero children's fees beside another family's.
    guideline = np.ceil(spm_unit("ma_ccfa_fpg", period))
    assessed = exempt | (family_fee > 0) | (net_income <= guideline)
    return where(exempt, 0, capped_fee), assessed
