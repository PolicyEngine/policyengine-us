from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_nese_deduction,
    ssi_self_employment_net,
)
from policyengine_us.variables.gov.states.id.dhw.aabd.id_aabd_living_arrangement import (
    IDAAbdLivingArrangement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income_without_loss_offset import (
    ssi_countable_income_without_loss_offset,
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
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=34",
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
        shares = where(la == LA.COUPLE, 2, 1)

        # AABD cash = basic allowance - countable income, capped at max
        # (Section 514). Idaho mirrors SSI disregards (Sections 540-546).
        # IDAPA 16.03.05.403.06 disallows "Loss of Farm Income Subtracted
        # From Other Income", so a net farm loss counts as zero. Other
        # self-employment losses still net against other income as in SSI.
        year = period.this_year
        earnings_adjustment = 0
        if annual_input(person, year, "ssi_earned_income") is None:
            income = parameters(period).gov.states.id.dhw.aabd.self_employment
            sources = parameters(year).gov.ssa.ssi.income.sources
            farm_loss = max_(-person("farm_operations_income", year), 0)
            business_net = ssi_self_employment_net(person, year, sources) + farm_loss
            earnings_adjustment = ssi_nese_deduction(person, year, parameters)
            # IDAPA 401.04 ties Idaho's deduction to actual SE tax. The
            # modeled tax liability stands in for tax paid.
            over_minimum = business_net > income.deduction_minimum
            if income.deduction_rate and np.any(over_minimum):
                pays_se_tax = person("self_employment_tax", year) > 0
                earnings_adjustment = earnings_adjustment - where(
                    over_minimum & pays_se_tax,
                    business_net * income.deduction_rate,
                    0,
                )

        def countable(ssi_payment=None):
            return ssi_countable_income_without_loss_offset(
                person,
                period,
                parameters,
                ["farm_operations_income"],
                state=StateCode.ID,
                earnings_adjustment=earnings_adjustment,
                ssi_payment=ssi_payment,
            )

        # The SSI payment is unearned income too (Section 413), and one $20
        # disregard comes off the total (Sections 531 and 540). Group homes
        # and room and board keep income without it, because the model's room
        # and board allowance misses the yearly increases of Section 512.
        countable_income = where(
            single_rate | couple_rate,
            countable(_ssi_couple_income(person, period, "ssi")),
            countable(),
        )
        # Section 514 rounds a positive fraction of a dollar up, once for a
        # couple. Express need in cents first so storage error cannot add a
        # dollar.
        need = max_(0, basic_allowance - countable_income * shares)
        financial_need = np.ceil(np.round(need, 2))
        return min_(financial_need, max_payment) / shares
