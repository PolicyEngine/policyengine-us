from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    PERSON_ABOVE_THE_LINE_DEDUCTIONS,
    dependent_income_and_deductions,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    care_benefits_are_open,
)


def waiver_pay_outside_dependent_agi(person, period, parameters):
    """Schedule 1 line 8s for a dependent whose care benefits are settled."""
    if "irs_employment_income" not in parameters(period).gov.irs.gross_income.sources:
        return person.filled_array(0)
    dependent = person("is_tax_unit_dependent", period)
    return where(
        dependent & ~care_benefits_are_open(person, period, parameters),
        person("excluded_medicaid_waiver_payments", period),
        0,
    )


class dependent_adjusted_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent's adjusted gross income"
    unit = USD
    documentation = """
    The adjusted gross income of IRC 62 on a tax unit dependent's own return:
    their gross income with business, rental, farm, partnership and estate
    losses, and capital losses within the IRC 1211(b) limit, netted; less
    their own above-the-line deductions; plus their taxable Social Security.
    Business losses count within the IRC 461(l) limit, as for the filers.
    It starts from dependent_taxable_ss_magi's income measure and takes out
    the unemployment compensation the dependent excludes under IRC 85(c),
    which applied only in 2020. It adds the dependent's own taxable dependent
    care benefits (Form 1040 line 1e). As in that measure, the model
    attributes no above-the-line deduction it records only for the tax unit
    (health savings account contributions, which IRC 223(b)(6) denies to
    dependents anyway). It excludes qualified Medicaid waiver wages under
    IRC 131 and Notice 2014-7 unless Form 2441 line 26 remains open.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62#a",
        "https://www.law.cornell.edu/uscode/text/26/1211#b",
        "https://www.law.cornell.edu/uscode/text/26/86#a",
        "https://www.law.cornell.edu/uscode/text/26/85#c",
        "https://www.law.cornell.edu/uscode/text/26/129#a_2_B",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.irs.gross_income.sources
        income, _ = dependent_income_and_deductions(person, period, parameters)
        deductions = [
            PERSON_ABOVE_THE_LINE_DEDUCTIONS[deduction]
            for deduction in parameters(period).gov.irs.ald.deductions
            if deduction in PERSON_ABOVE_THE_LINE_DEDUCTIONS
        ]
        taxable_social_security = person("dependent_taxable_social_security", period)
        # The income measure counts all unemployment compensation received
        # (IRC 86(b)(2)(A)); the dependent's own return leaves out what IRC
        # 85(c) excludes, which taxable_unemployment_compensation figures.
        received = max_(0, person("total_unemployment_compensation", period))
        excluded_unemployment_compensation = max_(
            0, received - person("taxable_unemployment_compensation", period)
        )
        agi = (
            income
            - excluded_unemployment_compensation
            - add(person, period, deductions)
            + taxable_social_security
        )
        # dependent_income_and_deductions leaves out line 1e.
        if "taxable_dependent_care_benefits" in sources:
            agi = agi + person("taxable_dependent_care_benefits", period)
        excluded = waiver_pay_outside_dependent_agi(person, period, parameters)
        return where(
            excluded > 0,
            np.round(np.float64(agi) - np.float64(excluded), 2),
            agi,
        )
