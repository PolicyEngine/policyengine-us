from policyengine_us.model_api import *


class ok_federal_eitc_prior_year_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Prior-year earned income for the Oklahoma EITC election"
    unit = USD
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43 adopts the federal requirements in effect for 2020.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # Pub. L. 116-260, div. EE, sec. 211(b): earned income has the meaning
        # given in IRC 32(c), and on a joint return it is the sum of both
        # spouses' earned income for the preceding year. Printed as a note to
        # 26 U.S.C. 32 in the 2020 edition of the United States Code, whose
        # IRC 32(c)(2)(A) counts wages includible in gross income plus net
        # earnings from self-employment, less the IRC 164(f) deduction.
        "https://www.govinfo.gov/content/pkg/USCODE-2020-title26/html/USCODE-2020-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        # IRC 164(f), 2023 edition: the deduction for one-half of the
        # self-employment taxes.
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec164.htm",
    )
    defined_for = StateCode.OK
    documentation = """
    The filers' earned income for the preceding year, measured as IRC
    32(c)(2) measures this year's (ok_federal_eitc_earned_income), so the
    election compares the two years on the same basis.
    """

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Wages includible in gross income: prior-year wages less the
        # prior-year payroll deductions that kept them out of gross income,
        # as irs_employment_income does for this year.
        wages = person("employment_income_last_year", period)
        wages_in_gross_income = max_(
            0, wages - person("pre_tax_contributions_last_year", period)
        )
        # Net earnings from self-employment less the deductible part of the
        # prior year's self-employment tax, under that year's rates, wage base
        # and deduction share, as self_employment_tax_ald_person does for this
        # year.
        self_employment_income = person("self_employment_income_last_year", period)
        p = parameters(period.last_year).gov.irs
        combined_rate = (
            p.self_employment.rate.social_security + p.self_employment.rate.medicare
        )
        net_earnings = self_employment_income * (
            1 - p.ald.misc.employer_share * combined_rate
        )
        net_earnings = where(
            net_earnings < p.self_employment.net_earnings_exemption,
            0,
            net_earnings,
        )
        social_security_room = max_(0, p.payroll.social_security.cap - wages)
        self_employment_tax = (
            p.self_employment.rate.social_security
            * min_(net_earnings, social_security_room)
            + p.self_employment.rate.medicare * net_earnings
        )
        deductible_self_employment_tax = (
            self_employment_tax * p.ald.self_employment_tax.percent_deductible
        )
        earned_income = (
            wages_in_gross_income
            + self_employment_income
            - deductible_self_employment_tax
        )
        # The inputs carry only prior-year wages, payroll deductions and
        # Schedule C profit. Prior-year farm and partnership self-employment
        # earnings, taxable dependent care benefits, disability pensions,
        # strike benefits and excluded Medicaid waiver payments, which
        # eitc_earned_income takes into account for this year, have no
        # prior-year inputs and are left out.
        # Sec. 211(b)(2): on a joint return, the sum of both spouses'
        # preceding-year earned income.
        filer = person("is_tax_unit_head_or_spouse", period)
        return max_(0, tax_unit.sum(earned_income * filer))
