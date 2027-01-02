from policyengine_us.model_api import *


class mn_cdcc_phase_out(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and dependent care expense credit phase out"
    unit = USD
    definition_period = YEAR
    reference = (
        # Through 2016: subdivision 2, and Schedule M1CD, Table for Line 7
        "https://www.revisor.mn.gov/statutes/2015/cite/290.067#stat.290.067.2",
        "https://web.archive.org/web/20170329044320/http://www.revenue.state.mn.us/Forms_and_Instructions/m1cd_15.pdf#page=2",
        "https://web.archive.org/web/20171026003829/http://www.revenue.state.mn.us/Forms_and_Instructions/m1cd_16.pdf#page=2",
        "https://www.revisor.mn.gov/statutes/2017/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/laws/2017/1/1/",
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1cd_18.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2019-12/m1cd_19.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_20.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
    )
    defined_for = "mn_cdcc_eligible"

    def formula(tax_unit, period, parameters):
        # Through 2016 the maximum fell by $18 ($36 for two or more) for each
        # $350 of income, or part of it, above the threshold. Schedule M1CD
        # lines 2–5 add back excluded retirement savings. Recover cents
        # before combining sources and filers so a step stays inclusive.
        p = parameters(period).gov.states.mn.tax.income.credits.cdcc
        dep_count = tax_unit("mn_cdcc_dependent_count", period)
        maximum = p.reduced_base_amount.calc(dep_count)
        income = np.round(tax_unit("adjusted_gross_income", period).astype(float), 2)
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        for source in (
            "traditional_401k_contributions",
            "traditional_403b_contributions",
            "traditional_ira_deduction",
            "self_employed_pension_contribution_ald_person",
        ):
            amount = np.round(person(source, period).astype(np.float64), 2)
            income = income + tax_unit.sum(amount * filer)
        income = np.round(income, 2)
        excess = max_(0, income - p.phaseout_threshold)
        steps = np.ceil(excess / p.phaseout_step.income)
        return maximum * max_(0, 1 - p.phaseout_step.fraction * steps)

    def formula_2017(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cdcc
        dep_count = tax_unit("mn_cdcc_dependent_count", period)
        # calculate pre-phaseout credit amount
        agi = tax_unit("adjusted_gross_income", period)
        # calculate post-phaseout credit amount
        excess_agi = max_(0, agi - p.phaseout_threshold)
        reduced_agi = excess_agi * p.phaseout_rate
        reduced_base_amount = p.reduced_base_amount.calc(dep_count)
        return max_(0, reduced_base_amount - reduced_agi)
