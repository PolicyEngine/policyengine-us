from policyengine_us.model_api import *


class ca_tanf_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "California CalWORKs gross earned income per person"
    unit = USD
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is
        # excluded from the AU (MPP 82-832.1(d)), is not counted.
        is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
        # Combine annual sources at cent precision before dividing by 12.
        # Adding separately converted monthly amounts can shift the MBSAC test.
        annual_earned = np.zeros(person.count, dtype=np.float64)
        for source in p.earned:
            annual_earned += np.round(
                person(source, period.this_year).astype(np.float64), 2
            )
        return annual_earned * is_member / MONTHS_IN_YEAR
