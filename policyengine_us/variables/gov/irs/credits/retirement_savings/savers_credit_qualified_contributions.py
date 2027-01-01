from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.retirement_savings.savers_credit_employer_pension_distributions import (
    pension_for_filer,
)


class savers_credit_qualified_contributions(Variable):
    value_type = float
    entity = Person
    label = "Retirement Savings Credit qualified contributions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25B/#d-2",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=97",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.retirement_saving
        contributions = add(
            person, period, p.qualified_retirement_savings_contributions
        )
        if "able_contributions_person" in p.qualified_retirement_savings_contributions:
            total = person("able_contributions_person", period)
            own_able = person("savers_credit_own_able_contributions", period)
            # Section 25B(d)(1) counts only the beneficiary's contributions.
            others = where(own_able == -1, 0, max_(total - max_(own_able, 0), 0))
            contributions = contributions - others

        # Form 8880 line 4. The ABLE input already covers the testing
        # period and spouse. The list includes this year's own payments.
        distributions = add(person, period, p.distributions)
        accounts = "retirement_distributions" in p.distributions
        pensions = "savers_credit_employer_pension_distributions" in p.distributions
        if accounts or pensions:
            joint_filer = person.tax_unit("tax_unit_is_joint", period) & person(
                "is_tax_unit_head_or_spouse", period
            )
            # Section 25B(d)(2)(B), (D). Both current filers must also
            # have been joint filers together in the distribution year.
            for offset in (0, 1, 2):
                year = period.offset(-offset, "year")
                if year.start.year < 2015:
                    continue
                paired = (
                    joint_filer
                    & person.tax_unit("tax_unit_is_joint", year)
                    & person("is_tax_unit_head_or_spouse", year)
                )
                if accounts:
                    own = person("retirement_distributions", year)
                    if offset:
                        distributions = distributions + own
                    combined = person.tax_unit.sum(where(paired, own, 0))
                    distributions = distributions + where(paired, combined - own, 0)
                # This year's pension already includes the spouse's share.
                if offset and pensions:
                    distributions = distributions + pension_for_filer(
                        person, year, period, paired, parameters
                    )
        return max_(contributions - distributions, 0)
