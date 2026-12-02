from policyengine_us.model_api import *


class mn_mfip_federal_cash(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP cash eligible for federal TANF funding"
    documentation = (
        "Estimates the TANF-eligible share of the grant by allocating cash "
        "equally among paid members. It measures eligibility for federal "
        "funding under the immigration rules."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        status = person("immigration_status", period).decode_to_str()
        qualified = person("is_citizen_or_legal_immigrant", period)
        past_bar = (
            person("years_since_us_entry", period)
            >= parameters(period).gov.hhs.tanf.five_year_bar_years
        )
        exempt_status = np.isin(
            status, ["CITIZEN", "REFUGEE", "ASYLEE", "DEPORTATION_WITHHELD"]
        )

        annual_cash = 0
        for month in period.get_subperiods(MONTH):
            exempt = exempt_status | person("mn_mfip_five_year_bar_exempt", month)
            paid = person("mn_mfip_payment_member", month)
            paid_count = spm_unit.sum(paid)
            federal_count = spm_unit.sum(paid & qualified & (past_bar | exempt))
            share = federal_count / max_(paid_count, 1)
            annual_cash = annual_cash + spm_unit("mn_mfip", month) * share
        return annual_cash
