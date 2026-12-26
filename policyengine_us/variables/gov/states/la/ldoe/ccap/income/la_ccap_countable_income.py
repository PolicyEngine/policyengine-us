from policyengine_us.model_api import *

# Income of these kinds counts only for an adult who is known to be the head of
# household or the spouse.
KNOWN_SPOUSE_SOURCES = (
    "sstb_self_employment_income",
    "partnership_self_employment_net_earnings",
)


class la_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP countable income"
    unit = USD
    reference = "https://www.doa.la.gov/media/043btqeh/28v165.docx"
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.la.ldoe.ccap.income
        person = spm_unit.members
        # LAC 28:CLXV.509.A.3.a counts gross earnings of the head of household
        # and the legal or non-legal spouse; minor unmarried parents are not
        # tracked separately at the moment.
        role = person("la_ccap_household_role", period)
        roles = role.possible_values
        # §509.A.3.a counts gross earnings. Wages cannot be negative, but a
        # business or farm that loses money yields zero gross earnings. Its
        # loss cannot offset wages or another business's earnings, so each
        # source is floored at zero.
        wages = add(person, period, p.wage_sources)
        self_employment = 0
        for source in p.self_employment_sources:
            self_employment = self_employment + max_(person(source, period), 0)
        # Where the inputs do not show whether an adult is the spouse, such as an
        # unmarried partner or a relative with a tax return of their own, count
        # wages and the net of the other kinds of business income.
        other_sources = [
            source
            for source in p.self_employment_sources
            if source not in KNOWN_SPOUSE_SOURCES
        ]
        net_self_employment = max_(add(person, period, other_sources), 0)
        earned = select(
            [role == roles.HEAD_OR_SPOUSE, role == roles.POSSIBLE_SPOUSE],
            [wages + self_employment, wages + net_self_employment],
            default=0,
        )
        countable_earned = spm_unit.sum(earned)
        # LAC 28:CLXV.509.A.3.b counts enumerated recurring unearned income of
        # all household members.
        unearned = spm_unit.sum(
            add(person, period, p.unearned_sources) * (role != roles.NON_MEMBER)
        )
        return countable_earned + unearned
