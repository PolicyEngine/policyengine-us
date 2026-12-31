from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.dhw.aabd.id_aabd_living_arrangement import (
    IDAAbdLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


class id_aabd(Variable):
    value_type = float
    entity = Person
    label = "Idaho AABD cash payment"
    unit = USD
    definition_period = MONTH
    defined_for = "id_aabd_eligible"
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=35",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=39",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=41",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.05.514",
    )

    def formula(person, period, parameters):
        la = person("id_aabd_living_arrangement", period)
        p = parameters(period).gov.states.id.dhw.aabd.payment
        LA = IDAAbdLivingArrangement

        # Section 501 raises only these allowances by the federal increases.
        rates = parameters(period).gov.ssa.ssi.amount
        single_rate = la == LA.SINGLE
        couple_rate = (la == LA.COUPLE) | (la == LA.ESSENTIAL_PERSON)
        federal_rate = select(
            [single_rate, couple_rate], [rates.individual, rates.couple], default=0
        )
        basic_allowance = federal_rate + p.basic_allowance[la]
        max_payment = p.amount[la]

        # Couples: regulation defines combined amounts (Section 501.02)
        # Both spouses are AABD participants, each gets half
        is_couple = la == LA.COUPLE
        per_person_allowance = where(is_couple, basic_allowance / 2, basic_allowance)
        per_person_max = where(is_couple, max_payment / 2, max_payment)

        # AABD cash = basic allowance - countable income, capped at max
        # (Section 514). Idaho mirrors SSI disregards (Sections 540-546).
        # The SSI payment is unearned income too (Section 413), and one $20
        # disregard comes off the total (Sections 531 and 540). Group homes
        # and room and board keep income without it, because the model's room
        # and board allowance misses the yearly increases of Section 512.
        unearned = person("ssi_marital_unearned_income", period) + _ssi_couple_income(
            person, period, "ssi"
        )
        countable_income = where(
            single_rate | couple_rate,
            ssi_countable_income(person, period, parameters, unearned_income=unearned),
            person("ssi_countable_income_monthly", period),
        )
        financial_need = max_(0, per_person_allowance - countable_income)
        return min_(financial_need, per_person_max)
