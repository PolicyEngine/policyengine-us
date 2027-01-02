from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def _ssi_left_out(person, period, parameters):
    """SSI due to spouses apart in a facility that the model doesn't pay.

    Once a spouse lives in a facility for good, each has an SSI rate and a
    budget of their own (20 CFR 416.414(b)). The model's SSI still counts both
    spouses' income together if both live in one, or if only
    is_in_medicaid_facility or medicaid_ltss_setting says that one does.
    Whoever enters ssi keeps that amount.
    """
    p = parameters(period).gov.ssa.ssi
    stays = person("il_aabd_long_term_care_resident", period) & ~person(
        "ssi_temporary_institutionalization_applies", period
    )
    spouse_index = _ssi_spouse_index(person, period.this_year)
    spouse = np.maximum(spouse_index, 0)
    together = person("ssi_couple_computation_applies", period) | person(
        "is_ssi_spousal_deeming_applies_monthly", period
    )
    left_out = (
        (stays | ((spouse_index >= 0) & stays[spouse]))
        & together
        & ~reported(person, "ssi", period)
    )
    if p.abolish_ssi or not left_out.any():
        return np.zeros(person.count)
    rate = ssi_living_arrangement_amount(
        person, period, parameters, p.amount.individual
    )
    own_income = _apply_ssi_exclusions_monthly(
        person("ssi_earned_income", period),
        person("ssi_unearned_income", period),
        parameters,
        period,
    )
    return where(left_out, max_(rate - own_income - person("ssi", period), 0), 0)


class il_aabd_countable_unearned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = (
        "Illinois Aid to the Aged, Blind or Disabled (AABD) countable unearned income"
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.100",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.120",
        "https://www.dhs.state.il.us/page.aspx?item=15350",
        "https://www.dhs.state.il.us/page.aspx?item=15419",
        "https://www.law.cornell.edu/cfr/text/20/416.414",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        gross_unearned_income = person(
            "il_aabd_gross_unearned_income", period
        ) + _ssi_left_out(person, period, parameters)
        wage_disregard = person(
            "il_aabd_flat_exemption_excess_over_unearned_income", period
        )
        unearned_disregard = p.flat - wage_disregard
        # 113.120(a) excludes long-term group care from the flat exemption.
        resident = person("il_aabd_long_term_care_resident", period)
        return where(
            resident,
            gross_unearned_income,
            max_(gross_unearned_income - unearned_disregard, 0),
        )
