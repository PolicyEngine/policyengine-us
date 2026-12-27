from policyengine_us.model_api import *

# These kinds count only for an adult with the role HEAD_OR_SPOUSE.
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
        is_head_or_spouse = role == roles.HEAD_OR_SPOUSE
        possible_spouse = role == roles.POSSIBLE_SPOUSE
        # §509.A.3.a counts gross earnings. Wages cannot be negative, but a
        # business or farm that loses money yields zero gross earnings. Its
        # loss cannot offset wages or another business's earnings, so each
        # source is floored at zero.
        wages = add(person, period, p.wage_sources)
        self_employment = 0
        for source in p.self_employment_sources:
            self_employment = self_employment + max_(person(source, period), 0)
        # LAC 28:CLXV.509.A.3.b counts enumerated recurring unearned income of
        # all household members.
        unearned = add(person, period, p.unearned_sources)
        # If the inputs do not show who is in the household, count every adult
        # with wages and the net of self-employment and farm income, but count at
        # least the full income of a parent whom ids name, who is in the
        # household whatever the others are. Where the inputs show every adult's
        # place, the full income is never the lower one.
        unclear_home = spm_unit.project(spm_unit.any(possible_spouse))
        is_known = is_head_or_spouse | (
            (role == roles.OTHER_MEMBER)
            & person("is_child", period.this_year)
            & ~unclear_home
        )
        full_income = spm_unit.sum(
            (wages + self_employment) * is_head_or_spouse + unearned * is_known
        )
        other_sources = [
            source
            for source in p.self_employment_sources
            if source not in KNOWN_SPOUSE_SOURCES
        ]
        net_self_employment = max_(add(person, period, other_sources), 0)
        net_income = spm_unit.sum(
            (wages + net_self_employment) * (is_head_or_spouse | possible_spouse)
            + unearned * (role != roles.NON_MEMBER)
        )
        return max_(full_income, net_income)
