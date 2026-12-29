from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_abd_status,
    ssi_age_reached,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)


class vt_aabd_ep(Variable):
    value_type = float
    entity = Person
    label = "Vermont state-administered Essential Person grant"
    definition_period = MONTH
    unit = USD
    reference = (
        # PDF pages 36, 43-45, 49-50
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2700-AABD.pdf#page=36",
        "https://legislature.vermont.gov/statutes/section/33/013/01301",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.aabd
        federal = parameters(period).gov.ssa.ssi.amount
        level = person("vt_aabd_ep_level", period)
        levels = level.possible_values
        arrangement = person("vt_aabd_living_arrangement", period)
        la = arrangement.possible_values
        independent = arrangement == la.INDEPENDENT
        other = arrangement == la.HOUSEHOLD_OF_ANOTHER
        spouse = person("vt_aabd_ep_is_spouse", period)
        valid_level = (level != levels.NONE) & ~(spouse & (level == levels.PARTIAL_34))
        couple_combined = federal.couple + p.amount.couple.INDEPENDENT
        individual_combined = federal.individual + p.amount.individual.INDEPENDENT
        individual_base = where(
            other,
            federal.individual * (1 - federal.one_third_reduction_rate)
            + p.amount.individual.HOUSEHOLD_OF_ANOTHER,
            individual_combined,
        )
        # vt_aabd_ep_resources_eligible already tests the marital unit's
        # household members.
        abd_eligible = (
            ssi_abd_status(person, period.this_year)
            & ssi_age_reached(person, period, parameters)
            & (independent | (other & spouse))
            & person("vt_aabd_ep_resources_eligible", period)
            & ~person("is_incarcerated", period)
        )
        spouse_index = _ssi_spouse_index(person, period.this_year)
        spouse_row = np.maximum(spouse_index, 0)
        couple_standard_applies = (
            abd_eligible & (spouse_index >= 0) & abd_eligible[spouse_row]
        )
        ssi_aabd_level = where(
            couple_standard_applies, couple_combined, individual_base
        )
        countable_income = person("vt_aabd_ep_countable_income", period)
        income_cents = np.rint(countable_income.astype(float) * 100)
        # Rule 2780(B)(1) waives the SSA application above the SSI/AABD level.
        above_level = income_cents > np.rint(ssi_aabd_level * 100)
        applied = person("vt_aabd_ep_applied_for_ssi", period)
        # 33 V.S.A. § 1301(3) requires receipt whenever federal SSI is payable.
        eligible_for_ssi = person("ssi_if_takes_up", period) > 0
        # A receipt flag alone cannot establish a payment of unknown size.
        receives_ssi = (person("ssi", period) > 0) | (
            person("receives_ssi", period) & eligible_for_ssi
        )
        abd_eligible &= receives_ssi | ((applied | above_level) & ~eligible_for_ssi)
        # Rules 2780(A), 2783.1 and 2784(C): an eligible couple receives one
        # grant for a shared essential person. The rules do not address
        # different levels for each spouse; use the highest level certified for
        # either spouse.
        certified = abd_eligible & valid_level
        person_eligible = abd_eligible & (
            _ssi_couple_total(person, period.this_year, certified.astype(int)) > 0
        )
        rates = where(certified, p.ep.rate[level], 0)
        rate = max_(rates, where(spouse_index >= 0, rates[spouse_row], 0))
        count = _ssi_couple_total(person, period.this_year, person_eligible.astype(int))
        couple = count > 1
        # Rule 2784(B)-(C): the individual maximum is the combined couple
        # payment, the another-household maximum is the combined independent
        # individual payment, and the couple maximum adds an increment to the
        # combined couple payment. Both 2026 geographic schedules have the
        # same amounts.
        maximum = where(
            other,
            individual_combined,
            couple_combined + couple * p.ep.couple_increment,
        )
        base = where(couple, couple_combined, individual_base)
        # Derive the partial levels from rule 2784(A). Subtract in cents
        # before dropping cents from the grant under the Rule 2786 memo.
        standard_cents = np.rint((base + rate * (maximum - base)) * 100)
        grant = max_(standard_cents - income_cents, 0) // 100
        # NOTE: The rule 2784 application-month proration is not modeled.
        eligible = person_eligible & (independent | ~couple)
        return eligible * grant / max_(count, 1)
