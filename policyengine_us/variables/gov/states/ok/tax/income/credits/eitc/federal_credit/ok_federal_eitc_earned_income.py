from policyengine_us.model_api import *


class ok_federal_eitc_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Earned income for the Oklahoma EITC computation"
    unit = USD
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43: "using the same requirements ... in effect for
        # computation of the earned income tax credit for federal income tax
        # purposes for the 2020 income tax year".
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # IRC 32(c)(2)(A)(ii) in the 2020 edition: net earnings from
        # self-employment "shall be determined with regard to the deduction
        # allowed to the taxpayer by section 164(f)".
        "https://www.govinfo.gov/content/pkg/USCODE-2020-title26/html/USCODE-2020-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
    )
    defined_for = StateCode.OK
    documentation = """
    The filers' earned income for the federal EITC (Form 511-EIC line 15), as
    the 2020 federal rules measure it. Those rules take off the deductible part
    of self-employment tax. If a reform repeals that federal deduction, this
    still takes it off.
    """

    def formula(tax_unit, period, parameters):
        earned_income = tax_unit("eitc_earned_income", period)
        if above_the_line(parameters, period, ["self_employment_tax_ald"]):
            return earned_income
        self_employment_tax = tax_unit_non_dep_sum(
            "self_employment_tax", tax_unit, period
        )
        percent_deductible = parameters(
            period
        ).gov.irs.ald.self_employment_tax.percent_deductible
        return max_(0, earned_income - self_employment_tax * percent_deductible)
