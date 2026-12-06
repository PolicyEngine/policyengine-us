from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.al.dhr.ssp.al_ssp_non_ssi import receives_ssi


def _gross_income(person, period):
    return (
        max_(person("ssi_unearned_income", period), 0)
        + max_(person("ssi_earned_income", period), 0)
        + person("ssi_in_kind_support_and_maintenance_monthly", period)
    )


def _nursing_award(person, period, parameters):
    p = parameters(period).gov.states.al.dhr.ssp.mandatory_nursing
    program = person("al_ssp_1973_nursing_program", period)
    ssi = person("ssi", period)
    mandatory = where(
        ssi > 0,
        where(
            _gross_income(person, period) + ssi < p.income_limit[program],
            p.ssi_payment[program],
            0,
        ),
        person("al_ssp_1973_non_ssi_nursing_award", period),
    )
    temporary = person("al_ssp_temporary_nursing_stay_amount", period)
    return where(
        temporary > 0,
        temporary,
        where(program != program.possible_values.NONE, mandatory, 0),
    )


def _non_ssi_award(person, period, parameters, standard):
    p = parameters(period).gov.ssa.ssi.amount
    couple = person("al_ssp_non_ssi_couple", period)
    spouse = np.maximum(_ssi_spouse_index(person, period), 0)
    fbr = ssi_living_arrangement_amount(
        person, period, parameters, where(couple, p.couple, p.individual)
    )
    countable = person("al_ssp_countable_income", period)
    excess = max_(countable - fbr, 0)
    single_excess = where(excess % 1 == 0.5, np.ceil(excess), excess)
    single_award = np.floor(standard - single_excess + 0.5)

    # An odd whole dollar of couple excess gives the wife the extra dollar.
    # Use member order when both spouses have the same sex.
    male = person("is_male", period)
    round_up = where(male == male[spouse], np.arange(person.count) < spouse, ~male)
    couple_award = standard - excess / 2
    odd_dollar = excess % 2 == 1
    couple_award = np.floor(couple_award + where(odd_dollar & ~round_up, 0, 0.5))

    gross = _gross_income(person, period)
    gross = gross + where(couple, gross[spouse], 0)
    limit = person("al_ssp_gross_income_limit", period)
    within_limit = (limit == 0) | (gross <= limit)
    return where(within_limit, max_(where(couple, couple_award, single_award), 0), 0)


def al_ssp_award(person, period, parameters, category, standard):
    values = category.possible_values
    setting = person("al_ssp_care_setting", period)
    nursing = (
        (setting == setting.possible_values.NURSING_FACILITY)
        | (category == values.FCMP_NURSING_CARE)
        | (category == values.NURSING_CARE)
    )
    level_b = category == values.IHC_LEVEL_B
    home_care = (
        (category == values.IHC_LEVEL_A) | level_b | (category == values.FOSTER_CARE)
    )
    cerebral_palsy = category == values.CEREBRAL_PALSY
    grandfathered = person("al_ssp_grandfathered", period)
    legacy_home_care = home_care & (
        person("al_ssp_september_1986_recipient", period) | (grandfathered & level_b)
    )
    specialized = (
        home_care
        & person("al_receives_elderly_disabled_medicaid_waiver", period)
        & person("al_meets_snf_criteria", period)
    )
    ssi_route = (
        (legacy_home_care | specialized | (grandfathered & cerebral_palsy))
        & person("is_ssi_eligible", period)
        & receives_ssi(person, period)
    )
    p = parameters(period).gov.states.al.dhr.ssp
    ssi_award = where(level_b & ~legacy_home_care, p.amount.IHC_LEVEL_A, standard)
    optional = where(
        ssi_route,
        ssi_award,
        where(
            person("al_ssp_non_ssi", period),
            _non_ssi_award(person, period, parameters, standard),
            0,
        ),
    )
    return where(nursing, _nursing_award(person, period, parameters), optional)
