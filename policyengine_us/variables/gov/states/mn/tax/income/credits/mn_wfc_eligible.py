from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_filing_status_eligible


class mn_wfc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Minnesota working family credit eligibilty status"
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/2021/cite/290.0671",
        "https://www.revisor.mn.gov/statutes/cite/290.0671",
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-A",
        "https://www.law.cornell.edu/uscode/text/26/32#d",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=17",
        # Am I eligible? and Exception for Those Who are Married and Filing
        # Separately
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1cwfc-26_0.pdf#page=3",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc
        person = tax_unit.members
        # The filer age limits apply only without an IRC 32 qualifying child.
        has_qualifying_child = tax_unit.any(person("is_eitc_qualifying_child", period))
        age = person("age", period)
        min_age = p.wfc.eligible.childless_adult_age.minimum
        max_age = p.wfc.eligible.childless_adult_age.maximum
        in_age_range = (age >= min_age) & (age <= max_age)
        age_eligible = in_age_range & ~person("is_tax_unit_dependent", period)
        # IRC 32(c)(1)(A)(ii)(III): without a qualifying child, the filer must
        # not be a dependent of another taxpayer. Minn. Stat. 290.0671, subd.
        # 1(a)(1) changes only the childless age range and keeps "otherwise
        # eligible for a credit under section 32". IRS Publication 596, Rule 12,
        # applies the test to both spouses on a joint return (PDF p. 17) and
        # excepts a filer whose would-be claimant is not required to file and
        # files no return or only for a refund of tax withheld or estimated tax
        # paid (PDF p. 18).
        # Candidate: us-mn:wfc-claimant-filing-exception
        dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        demographic_eligible = has_qualifying_child | (
            tax_unit.any(age_eligible) & ~dependent_elsewhere
        )
        # determine investment income eligibility using federal EITC rules
        invinc_eligible = tax_unit("eitc_investment_income_eligible", period)
        # Minn. Stat. 290.0671, subd. 1(a) requires eligibility for the
        # federal EITC, so the IRC 32(d) joint-return requirement applies,
        # with the IRC 32(d)(2) separated-spouse exception where enabled.
        filing_status_eligible = eitc_filing_status_eligible(
            tax_unit,
            period,
            parameters,
            p.wfc.eligible.separated_spouse_exception,
        )
        # IRC 32(d)(1): spouses without a qualifying child who file two returns
        # don't get the credit, also when their filing status says SINGLE.
        filing_status_eligible &= ~tax_unit(
            "eitc_childless_filer_with_spouse_on_another_return", period
        )
        # Section 32(c)(1)(E) needs a social security number valid for the EITC
        # from the filer and any spouse. Minnesota waives that from 2023, when
        # it stopped applying section 32(m).
        meets_identification_requirements = p.wfc.eligible.itin_eligible | tax_unit(
            "filer_meets_eitc_identification_requirements", period
        )
        # determine WFC eligibility
        return (
            demographic_eligible
            & invinc_eligible
            & filing_status_eligible
            & meets_identification_requirements
        )
