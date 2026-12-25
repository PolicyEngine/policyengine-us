from policyengine_us.model_api import *


class is_ssi_qualified_noncitizen(Variable):
    value_type = bool
    entity = Person
    label = "Is an SSI qualified noncitizen"
    documentation = (
        "Whether a noncitizen meets one of SSI's exceptions: a permanent "
        "resident with 40 work quarters, or a refugee, asylee, person whose "
        "deportation is withheld, or Cuban or Haitian entrant within seven "
        "years of the admission or grant, including one who is now a "
        "permanent resident. years_since_us_entry holds one number for the "
        "whole year, so a person whose seven years end during the year keeps "
        "or loses every month of it. Not modeled: the exceptions for veterans "
        "and active-duty members and their families, for people who received "
        "SSI or lived here on August 22, 1996, and for American Indians born "
        "abroad, trafficking victims treated as refugees, and the special "
        "laws for some Afghan and Ukrainian parolees."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/8/1612#a",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502100",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi
        p_status = p.eligibility.status
        status = person("immigration_status", period)
        status_str = status.decode_to_str()
        permanent_resident = status == status.possible_values.LEGAL_PERMANENT_RESIDENT

        # 8 USC 1612(a)(2)(B): permanent residents with 40 work quarters.
        has_quarters = (
            person("ssi_qualifying_quarters_earnings", period)
            >= p.income.sources.qualifying_quarters_threshold
        )

        # 8 USC 1612(a)(2)(A): until seven years after admission or grant,
        # whatever the present status.
        within_time_limit = (
            person("years_since_us_entry", period)
            < p_status.time_limited_exception.years
        )
        time_limited = np.isin(status_str, p_status.time_limited_exception.statuses)
        from_time_limited = person("is_ssi_lpr_in_time_limited_category", period)

        meets_exception = select(
            [permanent_resident, time_limited],
            [
                has_quarters | (from_time_limited & within_time_limit),
                within_time_limit,
            ],
            default=True,
        )
        return (
            np.isin(status_str, p_status.qualified_noncitizen_status) & meets_exception
        )
