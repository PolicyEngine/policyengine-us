from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    spouse_members,
    SCHEDULE_START,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_gross_income import (
    income_members,
    dollars,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_net_income import (
    annual_earnings,
    withholding,
)


def earnings_exemption(spm_unit, period, parameters):
    # County Code 2.102.100(I) applies the scale once per earner.
    person = spm_unit.members
    year = period.this_year
    earnings = annual_earnings(person, year)
    scale = parameters(period).gov.local.ca.la.general_relief.earnings_exemption
    exemption = scale.calc(earnings / 12)
    if period.start.date < SCHEDULE_START:
        return spm_unit.sum(exemption)
    _, pair, eligible = spouse_members(spm_unit, period)
    _, _, deductions = withholding(spm_unit, year, earnings)
    # A supplied case net equal to gross leaves no withholding to allocate.
    gross = dollars(spm_unit("la_general_relief_gross_income", year))
    net = dollars(spm_unit("la_general_relief_net_income", year))
    deductions = min_(deductions, spm_unit.project(max_(gross - net, 0)))
    exempt = min_(exemption, max_(earnings - deductions, 0) / 12)
    return where(
        spm_unit.any(pair),
        spm_unit.sum((pair & eligible) * exempt),
        spm_unit.sum(exemption),
    )


class la_general_relief_net_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Limit for the Los Angeles County General Relief net income requirements"
    definition_period = MONTH
    # Person has to be a resident of LA County
    defined_for = "in_la"
    # PDF pages 4, 7
    reference = "https://file.lacounty.gov/SDSInter/dpss/1147880_intake-packet-gr-english.pdf#page=4"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.la.general_relief.eligibility.limit.income
        spouse_case = spm_unit("la_general_relief_spouse_case", period)
        applicant_limit = where(spouse_case, p.applicant.married, p.applicant.single)
        recipient = spm_unit("la_general_relief_recipient", period)
        # County Code 2.102.100(I) exempts earnings only.
        married_limit = where(
            spm_unit.any(
                income_members(spm_unit, period)[0]
                & (annual_earnings(spm_unit.members, period.this_year) > 0)
            ),
            p.recipient_married,
            p.applicant.married,
        )
        recipient_limit = where(spouse_case, married_limit, p.recipient)
        return where(recipient, recipient_limit, applicant_limit)
