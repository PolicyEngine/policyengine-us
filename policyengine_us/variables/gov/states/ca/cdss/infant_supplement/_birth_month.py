from policyengine_us.model_api import MONTHS_IN_YEAR


def unborn_children(person, period, parameters):
    birth_month = person("social_security_birth_month", period.this_year)
    birth_year = person("birth_year", period.this_year)
    birth_month_known = (birth_month > 0) & (birth_month <= MONTHS_IN_YEAR)
    before_birth = (birth_year > period.start.year) | (
        (birth_year == period.start.year) & (birth_month > period.start.month)
    )
    p = parameters(period).gov.states.ca.cdss.infant_supplement
    return p.pay_from_birth_month & birth_month_known & before_birth
