from policyengine_us.model_api import *


class mn_niit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota Net Investment Income Tax (NIIT)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2025-11/m1m-24.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.033",
        # 31 U.S.C. 3124(a): states may not tax interest on U.S. obligations.
        "https://www.law.cornell.edu/uscode/text/31/3124#a",
        # 2026 Schedule NIIT, lines 1-9
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/niit-26.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        """
        Computes Minnesota's net investment income tax using a bracket structure.
        Currently, the brackets are defined such that:
          - Amounts up to $1,000,000 are taxed at 0%
          - Amounts above $1,000,000 are taxed at 1%
        """
        p = parameters(period).gov.states.mn.tax.income.niit
        # Minnesota defines its NIIT base following the IRC, except exempting
        # gains from some agricultural/rural/forested land. We do not account
        # for this exemption (Schedule NIIT lines 2 and 7).
        net_investment_income = tax_unit("net_investment_income", period)
        # Minn. Stat. 290.033(a) adopts section 1411(c), including line 7.
        modifications = tax_unit_non_dep_sum(
            "net_investment_income_other_modifications", tax_unit, period
        )
        # Schedule NIIT line 3 removes interest on U.S. obligations, which
        # federal law bars states from taxing. Like net_investment_income,
        # count only the head's and spouse's.
        us_govt_interest = tax_unit_non_dep_sum(
            "us_govt_interest_person", tax_unit, period
        )
        mn_net_investment_income = max_(
            0, net_investment_income + modifications - us_govt_interest
        )
        return p.rate.calc(mn_net_investment_income)
